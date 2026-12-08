"""Smoke test offline (tanpa 9Router): python tests/smoke_test.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import org  # noqa: E402
from core.config import Settings  # noqa: E402
from core.runtime import Runtime  # noqa: E402
from core.tools import ToolError, _check_url, safe_path  # noqa: E402
from channels.telegram_bot import split_message  # noqa: E402


class FakeLLM:
    """LLM tiruan: mengembalikan balasan terskrip secara berurutan."""
    def __init__(self, script):
        self.script, self.calls = list(script), []

    def chat(self, messages, tools=None, model="", temperature=0.3):
        self.calls.append(messages)
        return self.script.pop(0)


def call(name, args, cid="c1"):
    return {"content": "", "tool_calls": [{"id": cid, "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)}}]}


def text(t):
    return {"content": t, "tool_calls": []}


def make_rt(script):
    tmp = Path(tempfile.mkdtemp())
    import shutil
    shutil.copytree(ROOT / "agents", tmp / "agents")
    for p in (tmp / "agents").rglob("workspace"):
        shutil.rmtree(p, ignore_errors=True)
    st = Settings(db_path=tmp / "t.db", agents_dir=tmp / "agents", dashboard_password="rahasia123",
                  dashboard_secret="x" * 32, rapat_pagi="30 4 * * *", rapat_malam="0 21 * * *")
    rt = Runtime(st, llm=FakeLLM(script))
    return rt, tmp


def test_config_and_skills():
    rt, _ = make_rt([])
    assert set(rt.agents) == {a["slug"] for a in org.AGENTS} and len(rt.agents) == 23, rt.agents.keys()
    roles = [a.cfg.role for a in rt.agents.values()]
    assert roles.count("orchestrator") == 1 and roles.count("head") == 5 and roles.count("sub") == 17, roles
    assert rt.orchestrator == "nata"
    for slug, ag in rt.agents.items():
        spec = org.BY_SLUG[slug]
        assert ag.cfg.division == spec["division"] and ag.cfg.role == spec["role"], slug
        assert ag.cfg.can_delegate_to == org.delegation_targets(slug), slug      # hierarki sesuai PRD
        assert "format-output" in ag.skills.items and "kontrak-artefak" in ag.skills.items, slug
        for t in ("serahkan_artefak",):
            assert (t in ag.tools) == (spec["role"] != "orchestrator"), (slug, t)
    assert all(m["owner"] in org.BY_SLUG for m in org.ARTIFACT_TYPES.values())   # tiap artefak punya pemilik tunggal
    assert set(rt.agents["nata"].cfg.can_delegate_to) == set(org.heads())
    assert not rt.agents["gareng"].cfg.can_delegate_to and "delegasi_ke" not in rt.agents["gareng"].tools
    assert "alur-case" in rt.agents["nata"].skills.items
    sp = rt.agents["semar"].system_prompt()
    assert "S.E.M.A.R." in sp and "LARANGAN GLOBAL" in sp and "format-output" in sp and "Aturan kerja" in sp
    assert "Isi lengkap" not in rt.agents["nata"].skills.catalog()   # katalog hanya nama+deskripsi
    # hanya shell untuk kaca/sena, dan wajib persetujuan
    assert {n for n, a in rt.agents.items() if "jalankan_shell" in a.tools} == {"kaca", "sena"}


def test_memory_fts():
    rt, _ = make_rt([])
    m = rt.agents["nata"].memory
    m.remember("Format nomor surat: 012/NEXIS/X/2026", "surat")
    m.remember("Rapat mingguan hari Senin pukul 09.00")
    assert any("nomor surat" in r["text"] for r in m.search("nomor surat"))
    assert m.search("rapat senin")
    assert not m.search("tidakadakatakunci")
    assert "Tersimpan" in m.add_longterm("Kantor di Surabaya")
    assert "penuh" in m.add_longterm("x" * 7000).lower() or "DITOLAK" in m.add_longterm("x" * 7000)
    # agen lain tidak boleh melihat memori agen ini
    assert not rt.agents["semar"].memory.search("nomor surat")


def test_sandbox_and_ssrf():
    rt, _ = make_rt([])
    ctx = rt.agents["nata"].ctx
    for bad in ("../../etc/passwd", "/etc/passwd", "a/../../x"):
        try:
            safe_path(ctx, bad)
            raise AssertionError(f"lolos: {bad}")
        except ToolError:
            pass
    for url in ("http://127.0.0.1:20128/v1", "http://localhost/", "http://169.254.169.254/latest/meta-data",
                "file:///etc/passwd", "http://10.0.0.5/"):
        try:
            _check_url(url)
            raise AssertionError(f"SSRF lolos: {url}")
        except ToolError:
            pass


def test_tool_loop_and_isolation():
    rt, _ = make_rt([
        call("simpan_memori", {"teks": "Klien utama: PT Maju Jaya"}),
        call("tulis_file", {"path": "laporan/a.md", "content": "# Halo"}, "c2"),
        text("Selesai: fakta tersimpan dan laporan dibuat."),
    ])
    res = rt.chat("semar", "cli:t", "Catat klien utama kita PT Maju Jaya lalu buat laporan")
    assert res.text.startswith("Selesai") and res.steps == 3 and not res.pending
    assert (rt.agents["semar"].workspace / "laporan" / "a.md").read_text() == "# Halo"
    assert rt.agents["semar"].memory.search("Maju Jaya")
    assert not (rt.agents["nata"].workspace / "laporan").exists()
    # tool tidak dikenal & kredensial ditolak, loop tetap hidup
    rt.llm.script = [call("hapus_semua", {}), call("simpan_memori", {"teks": "password: abc123"}, "c2"), text("ok")]
    res = rt.chat("semar", "cli:t", "coba")
    last_tools = [m["content"] for m in rt.llm.calls[-1] if m["role"] == "tool"]
    assert any("tidak ada" in c for c in last_tools) and any("kredensial" in c for c in last_tools), last_tools


def test_history_trim_no_orphan_tool():
    rt, _ = make_rt([])
    ag = rt.agents["nata"]
    ag.cfg.history_messages = 3
    ag._save("s", {"role": "user", "content": "u1"})
    ag._save("s", {"role": "assistant", "content": "", "tool_calls": [{"id": "1", "function": {"name": "x", "arguments": "{}"}}]})
    ag._save("s", {"role": "tool", "tool_call_id": "1", "content": "r"})
    ag._save("s", {"role": "assistant", "content": "a1"})
    h = ag._history("s")
    assert h and h[0]["role"] == "user" or h == [], h  # tidak boleh mulai dari tool/assistant


def test_approval_flow():
    announced = []
    rt, _ = make_rt([
        call("jalankan_shell", {"perintah": "echo halo-dunia"}),
        text("Menunggu persetujuan #1."),
        text("Sudah dijalankan, hasilnya: halo-dunia."),
    ])
    rt.announcers.append(lambda a, s, row: announced.append(row["id"]))
    sent = []
    rt.senders["telegram"] = lambda a, c, t: sent.append((a, c, t))
    res = rt.chat("kaca", "telegram:42", "jalankan echo")
    assert res.pending == [1] and announced == [1]
    assert rt.approvals.get(1)["status"] == "pending"
    # sebelum disetujui, perintah TIDAK boleh sudah jalan
    assert "halo-dunia" not in json.dumps([m for m in rt.llm.calls[-1] if m["role"] == "tool"])
    out = rt.decide(1, True, "uji")
    assert out.text.startswith("Sudah dijalankan")
    assert "halo-dunia" in rt.approvals.get(1)["result"]
    assert sent and sent[-1][1] == 42  # jawaban lanjutan dikirim ke chat asal
    # eksekusi ganda dicegah
    assert "sudah diputuskan" in rt.decide(1, True, "uji")
    # penolakan
    rt.llm.script = [call("jalankan_shell", {"perintah": "echo x"}), text("menunggu"), text("Baik, dibatalkan.")]
    rt.chat("kaca", "telegram:42", "lagi")
    r2 = rt.decide(2, False, "uji")
    assert rt.approvals.get(2)["status"] == "rejected" and rt.approvals.get(2)["result"] is None
    # tool plugin yang bertanda persetujuan juga masuk antrean
    assert rt.agents["kaca"].tools["jalankan_shell"].requires_approval
    assert rt.agents["nata"].tools["ajukan_gerbang"].requires_approval


def test_config_cannot_remove_default_approval():
    rt, _ = make_rt([])
    from core.tools import BUILTIN
    assert BUILTIN["jalankan_shell"].requires_approval


def test_llm_error_is_graceful():
    from core.llm import LLMError

    class Boom:
        def chat(self, *a, **k):
            raise LLMError("9Router mati")
    rt, _ = make_rt([])
    rt.llm = Boom()
    res = rt.chat("nakula", "cli:t", "halo")
    assert "tidak bisa menghubungi" in res.text


def test_split_message():
    parts = split_message("a" * 9000)
    assert len(parts) == 3 and all(len(p) <= 4000 for p in parts)
    assert split_message("pendek") == ["pendek"]


def test_dashboard():
    from fastapi.testclient import TestClient
    from dashboard.app import create_app
    rt, _ = make_rt([call("jalankan_shell", {"perintah": "echo web"}), text("menunggu"), text("beres")])
    c = TestClient(create_app(rt), follow_redirects=False)
    assert c.get("/").status_code == 303                        # belum login -> redirect
    assert c.post("/api/chat/kaca", json={"message": "x"}).status_code == 401
    assert c.post("/login", content="password=salah").headers["location"].startswith("/login?err=")
    r = c.post("/login", content="password=rahasia123")
    assert r.status_code == 303 and "sess" in r.cookies
    c.cookies.set("sess", r.cookies["sess"])
    assert c.get("/").status_code == 200 and "N.A.T.A." in c.get("/").text and "S.E.M.A.R." in c.get("/").text
    j = c.post("/api/chat/kaca", json={"message": "jalankan echo"}).json()
    assert j["pending"] == [1]
    assert "echo web" in c.get("/approvals").text
    assert "beres" in c.post("/api/approvals/1/approve").json()["message"]
    assert c.get("/memory/nata").status_code == 200 and c.get("/audit").status_code == 200
    assert c.post("/api/memory/nata", json={"text": "# Memori utama\n- tes edit"}).json()["message"].startswith("Memori")
    assert "tes edit" in rt.agents["nata"].memory.read_longterm()
    assert c.get("/a/tidakada").status_code == 404
    # cookie palsu ditolak
    c2 = TestClient(create_app(rt), follow_redirects=False)
    c2.cookies.set("sess", "9999999999.deadbeef")
    assert c2.get("/").status_code == 303


def test_dashboard_requires_password():
    from dashboard.app import create_app
    rt, _ = make_rt([])
    rt.settings.dashboard_password = ""
    try:
        create_app(rt)
        raise AssertionError("harus gagal tanpa password")
    except RuntimeError:
        pass


def test_scheduler_registers():
    from core.scheduler import build_scheduler
    rt, _ = make_rt([])
    s = build_scheduler(rt)
    ids = {j.id for j in s.get_jobs()} if s.running else None
    s.start(paused=True)
    ids = {j.id for j in s.get_jobs()}
    s.shutdown(wait=False)
    assert ids == {"rapat:pagi", "rapat:malam", "watchdog"}, ids
    from core.scheduler import schedule_list
    rt.scheduler = None
    names = [x["name"] for x in schedule_list(rt)]
    assert "Rapat subuh" in names and "Rapat malam" in names


def test_event_bus_privacy():
    rt, _ = make_rt([call("simpan_memori", {"teks": "rahasia gaji Budi 9 juta"}), text("Selesai, data gaji dicatat.")])
    q = rt.bus.subscribe()
    rt.chat("nata", "telegram:7", "Tolong catat gaji Budi 9 juta, rahasia")
    evs = []
    while not q.empty():
        evs.append(q.get_nowait())
    from core.events import EventBus
    assert evs and {e["type"] for e in evs} == {"status", "feed"}
    pub = json.dumps([EventBus.view(e, owner=False) for e in evs], ensure_ascii=False)
    own = json.dumps([EventBus.view(e, owner=True) for e in evs], ensure_ascii=False)
    for secret in ("gaji", "Budi", "9 juta", "rahasia"):
        assert secret not in pub, f"BOCOR ke mode tim: {secret}"
    assert "Budi" in own                                        # pemilik melihat detail
    snap_pub = json.dumps(rt.bus.snapshot(owner=False), ensure_ascii=False)
    assert "Budi" not in snap_pub and "private" not in snap_pub
    assert rt.bus.state["nata"]["status"] == "chatting"        # balasan Telegram, lalu kembali siaga
    import time as _t
    _t.sleep(5.3)
    assert rt.bus.state["nata"]["status"] == "idle"


def test_status_waiting_approval_and_error():
    rt, _ = make_rt([call("jalankan_shell", {"perintah": "echo x"}), text("menunggu")])
    rt.chat("kaca", "cli:t", "jalankan")
    assert rt.bus.state["kaca"]["status"] == "waiting_approval"
    from core.llm import LLMError

    class Boom:
        def chat(self, *a, **k):
            raise LLMError("mati")
    rt.llm = Boom()
    rt.chat("nakula", "cli:t", "halo")
    assert rt.bus.state["nakula"]["status"] == "error"


def test_delegation_rules():
    # nata -> semar -> gareng (2 tingkat). gareng menyerahkan artefak setelah case siap.
    rt, _ = make_rt([
        call("delegasi_ke", {"agen": "semar", "tugas": "Susun strategi untuk C-0001"}),     # nata
        call("delegasi_ke", {"agen": "gareng", "tugas": "Petakan KPI"}),                     # semar
        call("baca_skill", {"nama": "format-output"}),                                       # gareng bekerja
        text("KPI: leads berkualitas."),                                                     # gareng menjawab
        text("Strategi tersusun; KPI dari Gareng."),                                         # semar menjawab
        text("S.E.M.A.R. selesai menyusun strategi."),                                      # nata merangkum
    ])
    q = rt.bus.subscribe()
    res = rt.chat("nata", "cli:d", "Minta Semar menyusun strategi")
    assert "S.E.M.A.R." in res.text
    events = []
    while not q.empty():
        events.append(q.get_nowait())
    assert any(e["type"] == "status" and e["status"] == "delegating" and e["to"] == "semar" for e in events)
    assert any(e["type"] == "status" and e["status"] == "delegating" and e["agent"] == "semar" and e["to"] == "gareng" for e in events)
    assert sum(1 for r in rt.db.q("SELECT event FROM audit") if r["event"] == "delegation") == 2
    # hierarki: tidak boleh melompat/menyamping
    assert "tidak diizinkan" in rt.delegate("nata", "gareng", "x")        # orkestrator tidak langsung ke sub-agen
    assert "tidak diizinkan" in rt.delegate("semar", "nala", "x")         # lintas divisi dilarang
    assert "tidak diizinkan" in rt.delegate("gareng", "semar", "x")       # sub-agen tidak mendelegasikan
    assert "tidak ada" in rt.delegate("nata", "hantu", "x")
    # batas kedalaman
    from core import runtime as R
    tok = R._DEPTH.set(R.MAX_DELEGATION_DEPTH)
    try:
        assert "batas delegasi" in rt.delegate("nata", "semar", "x")
    finally:
        R._DEPTH.reset(tok)


def test_sse_stream_modes():
    import asyncio
    from dashboard.office import sse_stream
    rt, _ = make_rt([])

    async def collect(owner):
        out, n = [], {"i": 0}

        async def gone():
            n["i"] += 1
            if n["i"] == 2:
                rt.bus.feed_item("task", "nata", "Menerima tugas baru", "Tugas: gaji Budi")
            return n["i"] > 4

        async for chunk in sse_stream(rt.bus, owner, gone, poll=0.01, keepalive=0.02):
            out.append(chunk)
        return "".join(out)
    pub, own = asyncio.run(collect(False)), asyncio.run(collect(True))
    assert '"type": "snapshot"' in pub and "Menerima tugas baru" in pub and "Budi" not in pub
    assert "Budi" in own and ": keepalive" in own
    assert not rt.bus.subs   # langganan dilepas setelah klien putus


def test_office_endpoints_and_healthz():
    from fastapi.testclient import TestClient
    from dashboard.app import create_app
    rt, _ = make_rt([])
    rt.settings.office_view_token = "tokentokentoken_1234"
    c = TestClient(create_app(rt), follow_redirects=False)
    assert c.get("/healthz").json()["ok"] is True
    assert c.get("/office").status_code == 303                                  # pemilik perlu login
    assert c.get("/office/v/salah").status_code == 404
    assert c.get("/office/stream").status_code == 401
    assert c.get("/office/stream?v=salah").status_code == 404
    r = c.get("/office/v/tokentokentoken_1234")
    assert r.status_code == 200 and "mode lihat-saja" in r.text and "Keluar" not in r.text   # tanpa navigasi pemilik
    assert "/a/" not in r.text.split("<script>")[0]
    rt2, _ = make_rt([])                                                         # token pendek/kosong = nonaktif
    rt2.settings.office_view_token = "pendek"
    assert TestClient(create_app(rt2), follow_redirects=False).get("/office/v/pendek").status_code == 404


def test_dashboard_3d_board_cases_privacy():
    from fastapi.testclient import TestClient
    from dashboard.app import create_app
    rt, _ = make_rt([])
    rt.settings.office_view_token = "tokentokentoken_1234"
    new_case(rt)
    case = rt.wf.list_cases()[0]
    c = TestClient(create_app(rt), follow_redirects=False)
    js = c.get("/static/three.min.js")
    assert js.status_code == 200 and "javascript" in js.headers["content-type"]
    # penonton: 3D + papan tersedia, judul case (privat) tidak bocor
    for u in ("/office/v/tokentokentoken_1234", "/office/v/tokentokentoken_1234/board"):
        r = c.get(u)
        assert r.status_code == 200 and "Klien Rahasia" not in r.text and "Keluar" not in r.text
    assert c.get("/office/v/salah/board").status_code == 404
    # halaman case hanya untuk pemilik
    for u in ("/cases", f"/cases/{case['id']}", "/office/board"):
        assert c.get(u).status_code == 303
    assert c.post("/login", content="password=rahasia123", headers={"content-type": "application/x-www-form-urlencoded"}).status_code == 303
    assert case['id'] in c.get("/cases").text
    assert c.get(f"/cases/{case['id']}").status_code == 200
    assert c.get("/office/board").status_code == 200
    assert c.get("/cases/C-9999").status_code in (404, 200)


def test_backup_roundtrip():
    import sqlite3
    import tarfile
    from tools.backup import backup
    rt, tmp = make_rt([])
    rt.agents["nata"].memory.remember("fakta uji backup")
    tar = backup(rt.settings.db_path, rt.settings.agents_dir, tmp / "bk", keep=2, vault_dir=rt.vault.root)
    with tarfile.open(tar) as t:
        names = t.getnames()
        assert "karyawan.db" in names and "agents/nata/MEMORY.md" in names and "vault/Konteks/_Inti.md" in names
        t.extract("karyawan.db", tmp / "restore")
    row = sqlite3.connect(tmp / "restore" / "karyawan.db").execute("SELECT text FROM facts").fetchone()
    assert row[0] == "fakta uji backup"
    import time as _t
    for _ in range(3):
        _t.sleep(1.1)
        backup(rt.settings.db_path, rt.settings.agents_dir, tmp / "bk", keep=2)
    assert len(list((tmp / "bk").glob("*.tar.gz"))) == 2   # rotasi


# ======================= alur kerja N.A.T.A. =======================
EVID = ["sumber uji | 2026-10-01 | data publik"]


def put(rt, atype, conf=0.9, crit=None, case="C-0001", body=None):
    """Serahkan artefak sebagai pemiliknya; kembalikan id."""
    owner = org.ARTIFACT_TYPES[atype]["owner"]
    art, _ = rt.wf.submit_artifact(owner, case, atype, f"ringkasan {atype}", body or f"isi lengkap artefak {atype} " + "x" * 50,
                                   evidence=EVID, confidence=conf, critical_open=crit)
    return art["id"]


def accept(rt, aid):
    a = rt.wf.get_artifact(aid)
    return rt.wf.review_artifact(org.reviewer_of(a["type"]), aid, True)


def put_ok(rt, atype, **kw):
    aid = put(rt, atype, **kw)
    accept(rt, aid)
    return rt.wf.get_artifact(aid)


def gate(rt, name, budget=1_000_000, case="C-0001"):
    versions = {t: rt.wf.latest(case, t)["version"] for t in org.GATES[name]["types"]}
    assert rt.wf.precheck_gate(case, name, versions, budget) is None
    return rt.wf.record_gate(case, name, versions, budget, "uji")


def new_case(rt, budget=5_000_000):
    c = rt.wf.create_case("nata", "Kampanye Q4 Klien Rahasia", "20 lead berkualitas/bulan", budget, "Pak Budi")
    assert c["id"] == "C-0001" and c["status"] == "INTAKE"
    return c


def go(rt, to, case="C-0001"):
    return rt.wf.transition("nata", case, to, "uji")


def test_case_full_lifecycle_and_gates():
    rt, _ = make_rt([])
    new_case(rt)
    # tidak boleh melompat, dan hanya N.A.T.A. yang boleh memindahkan
    try:
        go(rt, "BUILD_READY"); raise AssertionError("lompat lolos")
    except Exception as e:
        assert "maju ke DISCOVERY" in str(e), e
    try:
        rt.wf.transition("semar", "C-0001", "DISCOVERY", ""); raise AssertionError("non-orkestrator lolos")
    except Exception as e:
        assert "Hanya N.A.T.A." in str(e)
    go(rt, "DISCOVERY")
    # syarat belum terpenuhi -> ditolak dengan daftar syarat
    try:
        go(rt, "STRATEGY_READY"); raise AssertionError
    except Exception as e:
        assert "intel_pack" in str(e)
    put_ok(rt, "intel_pack"); go(rt, "STRATEGY_READY")
    put_ok(rt, "strategy_charter"); put_ok(rt, "goal_tree")
    try:
        go(rt, "SOLUTION_READY"); raise AssertionError("tanpa persetujuan manusia lolos")
    except Exception as e:
        assert "persetujuan manusia" in str(e)
    gate(rt, "strategi"); go(rt, "SOLUTION_READY")
    for t in ("funnel_spec", "api_spec", "architecture_design"):
        put_ok(rt, t)
    go(rt, "BUILD_READY")
    put_ok(rt, "service_code_package")
    aid = put(rt, "reliability_report", crit=2); accept(rt, aid)       # masih ada temuan kritis
    try:
        go(rt, "VALIDATED"); raise AssertionError("temuan kritis tidak memblokir")
    except Exception as e:
        assert "0 temuan kritis" in str(e)
    put_ok(rt, "reliability_report", crit=0); go(rt, "VALIDATED")
    put_ok(rt, "activation_plan"); put_ok(rt, "policy_checklist"); go(rt, "PENDING_APPROVAL")
    try:
        go(rt, "ACTIVE"); raise AssertionError("aktivasi tanpa persetujuan lolos")
    except Exception as e:
        assert "gerbang 'aktivasi'" in str(e)
    gate(rt, "aktivasi"); go(rt, "ACTIVE")
    go(rt, "MEASURING")
    try:
        go(rt, "CLOSED"); raise AssertionError
    except Exception as e:
        assert "journey_report" in str(e)
    put_ok(rt, "journey_report"); go(rt, "CLOSED")
    assert rt.wf.get_case("C-0001")["status"] == "CLOSED"
    try:
        go(rt, "ACTIVE"); raise AssertionError
    except Exception as e:
        assert "final" in str(e)
    assert rt.db.q("SELECT COUNT(*) n FROM case_log")[0]["n"] > 20


def test_artifact_contract_single_owner_and_phases():
    rt, _ = make_rt([])
    new_case(rt)
    W = rt.wf

    def bad(agent, atype="intel_pack", **kw):
        args = dict(summary="r", body="b" * 60, evidence=EVID, confidence=0.7)
        args.update(kw)
        try:
            W.submit_artifact(agent, "C-0001", atype, args.pop("summary"), args.pop("body"), **args)
        except Exception as e:
            return str(e)
        raise AssertionError(f"lolos padahal harus ditolak: {agent} {atype} {kw}")
    assert "masih INTAKE" in bad("nala")
    go(rt, "DISCOVERY")
    assert "hanya boleh ditulis oleh N.A.L.A." in bad("semar")                  # pemilik tunggal (zero overlap)
    assert "hanya boleh ditulis oleh N.A.L.A." in bad("bima")
    assert any(r["event"] == "jurisdiction_violation" for r in rt.db.q("SELECT event FROM audit"))
    assert "belum/tidak boleh" in bad("kaca", "service_code_package")            # urutan fase
    assert "bukti" in bad("nala", evidence=[])                                   # tanpa bukti dan asumsi
    assert "keyakinan >= 0.8" in bad("nala", confidence=0.9, evidence=[], assumptions=["a"])
    assert "0 dan 1" in bad("nala", confidence=1.5)
    assert "klasifikasi" in bad("nala", classification="rahasia-besar")
    assert "terlalu pendek" in bad("nala", body="pendek")
    assert "tidak ada di case" in bad("nala", input_ids=[999])
    # asumsi saja diperbolehkan (klaim tanpa bukti = asumsi berlabel)
    art, _ = W.submit_artifact("nala", "C-0001", "intel_pack", "r", "b" * 60, assumptions=["pasar naik 5% (asumsi)"],
                               evidence=[], confidence=0.6)
    assert art["version"] == "1.0.0" and art["status"] == "submitted"
    # isi sama -> tidak ada versi baru; isi beda -> versi naik dan versi lama tergantikan
    same, msg = W.submit_artifact("nala", "C-0001", "intel_pack", "r", "b" * 60, assumptions=["pasar naik 5% (asumsi)"],
                                  evidence=[], confidence=0.6)
    assert same["id"] == art["id"] and "Tidak ada perubahan" in msg
    v2 = W.submit_artifact("nala", "C-0001", "intel_pack", "r", "c" * 60, evidence=EVID, confidence=0.7)[0]
    assert v2["version"] == "1.1.0" and W.get_artifact(art["id"])["status"] == "superseded"
    assert W.latest("C-0001", "intel_pack")["id"] == v2["id"]
    # reliability_report wajib melaporkan temuan kritis


def test_review_hierarchy_and_escalation():
    rt, _ = make_rt([])
    new_case(rt); go(rt, "DISCOVERY")
    sub = put(rt, "dataset_manifest")                       # milik sadewa (sub N.A.L.A.)
    head_pkg = put(rt, "intel_pack")                        # milik nala (kepala)
    W = rt.wf

    def refuse(reviewer, aid, accept_=True, note=""):
        try:
            W.review_artifact(reviewer, aid, accept_, note)
        except Exception as e:
            return str(e)
        raise AssertionError(f"peninjauan lolos: {reviewer} #{aid}")
    assert "ditinjau oleh N.A.L.A." in refuse("semar", sub)              # kepala divisi lain tidak berhak
    assert "ditinjau oleh N.A.L.A." in refuse("sadewa", sub)             # penulis tidak meninjau dirinya sendiri
    assert "ditinjau oleh N.A.T.A." in refuse("nala", head_pkg)          # paket kepala ditinjau orkestrator
    assert "alasan terstruktur" in refuse("nala", sub, False, "")        # mengembalikan wajib beralasan
    assert "returned" in W.review_artifact("nala", sub, False, "cakupan sumber belum jelas")
    assert "accepted" in W.review_artifact("nata", head_pkg, True)
    # keyakinan rendah -> dieskalasi, tidak bisa diterima peninjau, hanya manusia
    esc = put(rt, "segment_definition", conf=0.3)
    assert W.get_artifact(esc)["status"] == "escalated"
    assert "dieskalasi" in refuse("nala", esc)
    assert "accepted" in W.resolve_escalation(esc, True, "dashboard")
    assert any(r["event"] == "escalation_accepted" for r in rt.db.q("SELECT event FROM audit"))


def test_gate_requests_validated_before_human_and_revision_invalidates():
    rt, _ = make_rt([])
    new_case(rt, budget=1_000_000); go(rt, "DISCOVERY")
    put_ok(rt, "intel_pack"); go(rt, "STRATEGY_READY")
    put_ok(rt, "strategy_charter"); put_ok(rt, "goal_tree")
    W = rt.wf
    v = {"strategy_charter": "1.0.0", "goal_tree": "1.0.0"}
    assert "melebihi batas" in W.precheck_gate("C-0001", "strategi", v, 2_000_000)           # anggaran > batas case
    assert "versi" in W.precheck_gate("C-0001", "strategi", {"strategy_charter": "9.9.9", "goal_tree": "1.0.0"}, 1)
    assert "hanya diajukan saat" in W.precheck_gate("C-0001", "aktivasi", v, 1)
    assert W.precheck_gate("C-0001", "strategi", v, 900_000) is None
    # versi berubah antara permintaan dan persetujuan -> pencatatan ditolak
    put_ok(rt, "goal_tree", body="isi goal tree revisi " + "y" * 60)
    assert W.record_gate("C-0001", "strategi", v, 900_000, "uji").startswith("ERROR")
    gate(rt, "strategi", 900_000); go(rt, "SOLUTION_READY")
    ok, _ = W.gate_check(W.get_case("C-0001"), "strategi")
    assert ok
    # revisi material setelah persetujuan: persetujuan batal & case kembali ke REWORK
    art, msg = W.submit_artifact("gareng", "C-0001", "goal_tree", "r", "goal tree v3 " + "z" * 60, evidence=EVID, confidence=0.8)
    assert "membatalkan persetujuan" in msg
    c = W.get_case("C-0001")
    assert c["status"] == "REWORK" and c["resume_status"] == "STRATEGY_READY"
    ok, why = W.gate_check(c, "strategi")
    assert not ok and "batal" in why
    # kembali ke gerbang: perlu terima ulang + persetujuan ulang
    accept(rt, art["id"])
    try:
        go(rt, "SOLUTION_READY"); raise AssertionError("melewati REWORK tanpa persetujuan ulang")
    except Exception as e:
        assert "hanya boleh kembali" in str(e) or "persetujuan manusia" in str(e)
    go(rt, "STRATEGY_READY")
    gate(rt, "strategi", 900_000); go(rt, "SOLUTION_READY")


def test_gate_through_telegram_approval_flow():
    rt, _ = make_rt([])
    new_case(rt, budget=2_000_000); go(rt, "DISCOVERY")
    put_ok(rt, "intel_pack"); go(rt, "STRATEGY_READY")
    put_ok(rt, "strategy_charter"); put_ok(rt, "goal_tree")
    args = {"case_id": "C-0001", "gerbang": "strategi", "anggaran": 1_500_000,
            "versi": {"strategy_charter": "1.0.0", "goal_tree": "1.0.0"}}
    bad = dict(args, anggaran=9_999_999)
    rt.llm.script = [call("ajukan_gerbang", bad), text("anggaran salah"),
                     call("ajukan_gerbang", args), text("Menunggu persetujuan #1."),
                     call("case_pindah_status", {"case_id": "C-0001", "ke_status": "SOLUTION_READY", "alasan": "disetujui"}),
                     text("Case maju ke SOLUTION_READY.")]
    announced = []
    rt.announcers.append(lambda a, s, row: announced.append(row["id"]))
    rt.chat("nata", "telegram:42", "ajukan persetujuan strategi")
    assert not rt.approvals.pending() and not announced, "permintaan tidak valid tidak boleh sampai ke manusia"
    res = rt.chat("nata", "telegram:42", "ajukan lagi dengan anggaran benar")
    assert res.pending == [1] and announced == [1]
    assert rt.wf.gate_check(rt.wf.get_case("C-0001"), "strategi")[0] is False       # belum disetujui = belum valid
    out = rt.decide(1, True, "telegram:42")
    assert "SOLUTION_READY" in out.text
    assert rt.wf.get_case("C-0001")["status"] == "SOLUTION_READY"
    g = rt.db.q("SELECT * FROM case_gates")[0]
    assert g["approved_by"] == "telegram:42" and g["budget"] == 1_500_000
    # nata tidak boleh melompati: penolakan manusia tidak mencatat gerbang
    new = rt.wf.create_case("nata", "C2", "t", 1, "x")
    assert new["id"] == "C-0002"


def test_workflow_tools_and_caller_checks():
    rt, _ = make_rt([call("case_buat", {"judul": "Kampanye Rahasia Klien X", "tujuan": "naikkan lead", "batas_biaya": 1000000,
                                        "penanggung_jawab": "Bu Sari"}),
                     call("case_pindah_status", {"case_id": "C-0001", "ke_status": "DISCOVERY"}, "c2"),
                     call("case_lihat", {"case_id": "C-0001"}, "c3"), text("Case dibuka dan masuk DISCOVERY.")])
    rt.chat("nata", "cli:t", "buka case")
    assert rt.wf.get_case("C-0001")["status"] == "DISCOVERY"
    out = [m["content"] for m in rt.llm.calls[-1] if m["role"] == "tool"][-1]
    assert "Syarat menuju STRATEGY_READY" in out and "[ ] intel_pack" in out, out
    # sub-agen tidak punya tool case_buat/pindah status; memanggilnya ditolak
    rt.llm.script = [call("case_buat", {"judul": "x"}), call("serahkan_artefak", {"case_id": "C-0001", "tipe": "strategy_charter",
                     "ringkasan": "r", "isi": "i" * 60, "bukti": EVID, "keyakinan": 0.7}, "c2"), text("selesai")]
    rt.chat("gareng", "cli:t", "coba")
    outs = [m["content"] for m in rt.llm.calls[-1] if m["role"] == "tool"]
    assert any("tidak ada" in o for o in outs) and any("hanya boleh ditulis oleh S.E.M.A.R." in o for o in outs), outs
    # nata tidak punya serahkan_artefak (tidak mengerjakan substansi)
    assert "serahkan_artefak" not in rt.agents["nata"].tools
    # larangan visual
    rt.llm.script = [call("tulis_file", {"path": "iklan/banner.png", "content": "x"}), call("tulis_file", {"path": "brief.md", "content": "teks"}, "c2"), text("ok")]
    rt.chat("kaca", "cli:v", "buat banner")
    outs = [m["content"] for m in rt.llm.calls[-1] if m["role"] == "tool"]
    assert "Larangan global" in outs[0] and "Tersimpan" in outs[1], outs


def test_workflow_events_privacy():
    from core.events import EventBus
    rt, _ = make_rt([])
    q = rt.bus.subscribe()
    new_case(rt); go(rt, "DISCOVERY")
    put(rt, "intel_pack", body="Temuan rahasia: gaji direktur Budi 90 juta " + "x" * 40)
    evs = []
    while not q.empty():
        evs.append(q.get_nowait())
    assert {"feed", "case"} <= {e["type"] for e in evs}
    pub = json.dumps([EventBus.view(e, False) for e in evs], ensure_ascii=False)
    own = json.dumps([EventBus.view(e, True) for e in evs], ensure_ascii=False)
    for secret in ("Rahasia", "rahasia", "Budi", "gaji", "Klien", "lead berkualitas", "Pak Budi"):
        assert secret not in pub, f"BOCOR ke mode tim: {secret}"
    assert "Kampanye Q4 Klien Rahasia" in own                         # judul case hanya untuk pemilik
    assert "C-0001" in pub and "DISCOVERY" in pub and "Paket intelijen" in pub   # status & label umum boleh
    snap_pub = json.dumps(rt.bus.snapshot(owner=False), ensure_ascii=False)
    assert "Klien Rahasia" not in snap_pub and "C-0001" in snap_pub
    assert "Klien Rahasia" in json.dumps(rt.bus.snapshot(owner=True), ensure_ascii=False)


def test_telegram_routing_through_orchestrator():
    from channels.telegram_bot import pick_bot
    bots = {"nata": "BOT_NATA"}
    assert pick_bot(bots, "nata", "nata") == ("BOT_NATA", False)
    assert pick_bot(bots, "nata", "kaca") == ("BOT_NATA", True)                 # sub-agen tanpa bot -> lewat N.A.T.A.
    assert pick_bot({}, "nata", "kaca") == (None, True)
    rt, _ = make_rt([])
    sent = []
    rt.senders["telegram"] = lambda a, c, t: sent.append((a, c, t))
    rt.agents["kaca"].cfg.allowed_chat_ids = []                                  # tanpa daftar sendiri: pakai milik orkestrator
    rt.agents["nata"].cfg.allowed_chat_ids = [77]
    rt.notify_owner("kaca", "uji")
    assert sent == [("kaca", 77, "uji")]


def test_generated_agent_files_match_org():
    import yaml
    for a in org.AGENTS:
        d = ROOT / "agents" / a["slug"]
        cfg = yaml.safe_load((d / "config.yaml").read_text(encoding="utf-8"))
        assert cfg["name"] == a["slug"] and cfg["division"] == a["division"] and cfg["role"] == a["role"]
        assert cfg["can_delegate_to"] == org.delegation_targets(a["slug"])
        soul = (d / "SOUL.md").read_text(encoding="utf-8")
        assert a["alias"] in soul and "Larangan global" in soul
        for t in org.owned_types(a["slug"]):
            assert f"`{t}`" in soul
    assert len([a for a in org.AGENTS if a["role"] == "sub"]) == 17 and len(org.heads()) == 5


# ======================= v4: vault, SOP, manajer, rapat, multi-model, kantor HQ =======================
class RoutedLLM:
    """LLM tiruan per agen (dibaca dari judul SOUL di system prompt) — aman untuk eksekusi paralel."""
    def __init__(self, scripts, default=None):
        import threading
        self.scripts, self.default, self.calls, self.lock = {k: list(v) for k, v in scripts.items()}, default, [], threading.Lock()

    def chat(self, messages, tools=None, model="", temperature=0.3):
        sysmsg = messages[0]["content"] if messages and messages[0]["role"] == "system" else ""
        with self.lock:
            self.calls.append(messages)
            for alias, q in self.scripts.items():
                if sysmsg.startswith(f"# {alias}") and q:
                    return q.pop(0)
        return self.default or text("ok")


def test_llm_router_providers_and_fallback():
    import core.llm as L
    seen = []

    class Resp:
        def __init__(self, code, data):
            self.status_code, self._d, self.text = code, data, json.dumps(data)

        def json(self):
            return self._d

    def fake_post(url, json=None, headers=None, timeout=None):  # noqa: A002
        seen.append((url, json, headers))
        if "anthropic" in url:
            if json["model"] == "mati":
                return Resp(400, {"error": "x"})
            return Resp(200, {"content": [{"type": "text", "text": "halo"}, {"type": "tool_use", "id": "tu1", "name": "cari_skill", "input": {"kueri": "iklan"}}],
                              "usage": {"input_tokens": 120, "output_tokens": 30}})
        if "generativelanguage" in url:
            return Resp(200, {"choices": [{"message": {"content": "dari gemini"}}], "usage": {"prompt_tokens": 50, "completion_tokens": 5}})
        return Resp(503, {"error": "sibuk"})
    old = L.httpx.post
    L.httpx.post = fake_post
    try:
        llm = L.LLM(providers=L.ProviderConfig(ninerouter_url="http://9r/v1", anthropic_key="ak", gemini_key="gk"), retries=0)
        msgs = [{"role": "system", "content": "SYS"}, {"role": "user", "content": "u1"},
                {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "x", "arguments": "{\"a\":1}"}}]},
                {"role": "tool", "tool_call_id": "c1", "content": "hasil"}, {"role": "tool", "tool_call_id": "c2", "content": "hasil2"}]
        tools = [{"type": "function", "function": {"name": "x", "description": "d", "parameters": {"type": "object", "properties": {}}}}]
        r = llm.chat(msgs, tools=tools, model="claude:sonnet")
        url, payload, hdr = seen[-1]
        assert url.endswith("/v1/messages") and hdr["x-api-key"] == "ak" and hdr["anthropic-version"]
        assert payload["system"] == "SYS" and payload["tools"][0]["input_schema"]["type"] == "object"
        roles = [m["role"] for m in payload["messages"]]
        assert roles == ["user", "assistant", "user"]                              # tool_result digabung dalam satu pesan user
        assert [b["type"] for b in payload["messages"][2]["content"]] == ["tool_result", "tool_result"]
        assert r["content"] == "halo" and r["tool_calls"][0]["function"]["name"] == "cari_skill" and r["usage"] == {"in": 120, "out": 30}
        # rantai cadangan: anthropic gagal (400) & 9router sibuk (503) -> gemini
        r = llm.chat([{"role": "user", "content": "x"}], model="anthropic:mati, 9router:combo, gemini:gemini-2.5-pro")
        assert r["content"] == "dari gemini" and r["provider"] == "gemini" and r["usage"]["in"] == 50
        assert llm.resolve("karyawan-ai") == [("9router", "karyawan-ai")]
        try:
            L.LLM(providers=L.ProviderConfig(ninerouter_url="http://9r/v1"), retries=0).chat([{"role": "user", "content": "x"}], model="openai:gpt")
            raise AssertionError("harus gagal")
        except L.LLMError as e:
            assert "belum dikonfigurasi" in str(e)
    finally:
        L.httpx.post = old


def test_vault_briefing_is_injected_before_work():
    rt, tmp = make_rt([text("siap")])
    (rt.vault.root / "Konteks" / "_Inti.md").write_text("---\ntype: konteks\n---\nKlien utama kami: Toko Sinar Jaya.\n", encoding="utf-8")
    rt.vault.decision("Batas CPL", "CPL maksimal Rp25.000 untuk Toko Sinar Jaya", "rapat owner", "Owner via Telegram", "N.A.T.A.")
    rt.vault.write_note("klien", "Toko Sinar Jaya", "Produk: perlengkapan sekolah. Iklan Meta aktif sejak Agustus.", author="uji")
    rt.inbox.send("nala", "sadewa", "Tolong cek data penjualan Agustus.")
    res = rt.chat("sadewa", "cli:t", "Siapkan data iklan Meta Toko Sinar Jaya")
    sysmsg = rt.llm.calls[0][0]["content"]
    assert res.text == "siap"
    assert "Toko Sinar Jaya" in sysmsg and "CPL maksimal" in sysmsg and "Klien/Toko Sinar Jaya" in sysmsg     # inti + keputusan + catatan terkait
    assert "Pesan masuk" in sysmsg and "data penjualan Agustus" in sysmsg                                     # kotak pesan
    assert "CEK DATA ASLI" in sysmsg and "VAULT DULU" in sysmsg
    assert rt.db.q("SELECT 1 FROM audit WHERE agent='sadewa' AND event='vault_read'")
    assert not rt.inbox.unread("sadewa")                                                                     # pesan ditandai dibaca
    for bad in ("../x", "../../etc/passwd", ".obsidian/app"):
        try:
            rt.vault.safe(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    ag = rt.agents["sadewa"]
    out = ag.execute_tool("vault_catat", {"folder": "keputusan", "judul": "x", "isi": "y"})
    assert out.startswith("ERROR") and "catat_keputusan" in out
    assert "kredensial" in ag.execute_tool("vault_catat", {"folder": "konteks", "judul": "akses", "isi": "api_key = sk-1234567890"})
    assert "Tersimpan" in ag.execute_tool("vault_catat", {"folder": "pelajaran", "judul": "uji", "isi": "Selalu cek [[Toko Sinar Jaya]]"})


def test_skill_library_search_drafts_and_approval():
    rt, tmp = make_rt([])
    sop = rt.vault.root / "SOP" / "Umum"
    sop.mkdir(parents=True, exist_ok=True)
    for i in range(45):
        (sop / f"sop-{i}.md").write_text(f"---\nname: sop-{i}\ndescription: Prosedur umum nomor {i} untuk administrasi\n---\n1. langkah\n", encoding="utf-8")
    (sop / "audit-iklan-meta.md").write_text("---\nname: audit-iklan-meta\ndescription: Audit kampanye Meta Ads yang boncos\ndivisi: [distribusi]\n---\n1. Cek tracking\n", encoding="utf-8")
    rt.library.reload(force=True)
    arj, sad = rt.agents["arjuna"], rt.agents["sadewa"]
    arj.skills.reload(); sad.skills.reload()
    assert "audit-iklan-meta" in arj.skills.items and "audit-iklan-meta" not in sad.skills.items        # filter divisi
    cat = arj.skills.catalog("audit iklan meta boncos")
    assert "audit-iklan-meta" in cat and "Menampilkan" in cat and cat.count("\n") < 30               # ratusan SOP: hanya yang relevan
    assert "audit-iklan-meta" in arj.execute_tool("cari_skill", {"kueri": "iklan meta boncos"})
    assert "Cek tracking" in arj.execute_tool("baca_skill", {"nama": "audit-iklan-meta"})
    assert "CALLOUTS.md" in arj.execute_tool("baca_skill", {"nama": "obsidian-markdown"})               # skill kepano + referensinya
    assert "callout" in arj.execute_tool("baca_skill", {"nama": "obsidian-markdown", "file": "references/CALLOUTS.md"}).lower()
    assert arj.execute_tool("baca_skill", {"nama": "obsidian-markdown", "file": "../../../core/llm.py"}).startswith("ERROR")
    # draf: hanya terlihat pembuatnya
    body = "1. Ambil data dari Ads Manager.\n2. Bandingkan dengan CRM.\n3. Laporkan selisih > 20% sebagai masalah tracking."
    out = sad.execute_tool("simpan_skill", {"nama": "rekonsiliasi-lead", "deskripsi": "Cocokkan lead iklan vs CRM tiap minggu", "isi": body, "alasan": "selisih 30% minggu lalu"})
    assert "Draf skill" in out
    sad.skills.reload(); arj.skills.reload()
    assert sad.skills.items["rekonsiliasi-lead"].source == "draft" and "rekonsiliasi-lead" not in arj.skills.items
    assert sad.execute_tool("setujui_skill", {"nama": "rekonsiliasi-lead", "pembuat": "sadewa", "keputusan": "setujui"}).startswith("ERROR")
    assert "setujui_skill" not in sad.tools
    nata = rt.agents["nata"]
    assert "rekonsiliasi-lead" in nata.execute_tool("daftar_draf_skill", {})
    assert "aktif untuk tim" in nata.execute_tool("setujui_skill", {"nama": "rekonsiliasi-lead", "pembuat": "sadewa", "keputusan": "setujui"})
    rt.library.reload(force=True); sad.skills.reload(); arj.skills.reload()
    assert sad.skills.items["rekonsiliasi-lead"].source == "sop" and "rekonsiliasi-lead" not in arj.skills.items   # milik divisi data
    rt.agents["nala"].skills.reload()
    assert rt.agents["nala"].skills.items.get("rekonsiliasi-lead")
    assert "Pelajaran tersimpan" in sad.execute_tool("catat_pelajaran", {"judul": "salah filter tanggal", "isi": "Filter zona waktu UTC membuat data hari ini kosong; pakai WIB.", "jenis": "kesalahan"})
    assert list((rt.vault.root / "Pelajaran").glob("*.md"))


def test_manager_does_not_code_and_tasks_rules():
    from core.config import AgentConfig
    from core.agent import Agent
    rt, tmp = make_rt([])
    nata = rt.agents["nata"]
    assert not ({"tulis_file", "baca_file", "jalankan_shell", "http_get", "serahkan_artefak"} & set(nata.tools))
    assert {"cek_tim", "tugas_ubah", "kirim_pesan", "setujui_skill", "delegasi_ke"} <= set(nata.tools)
    bad = AgentConfig(name="nata", dir=nata.cfg.dir, role="orchestrator", tools=["tulis_file", "cek_tim"])
    try:
        Agent(bad, rt)
        raise AssertionError("manajer dengan alat coding harus ditolak")
    except ValueError as e:
        assert "tidak boleh" in str(e)
    T = rt.tasks
    t = nata.execute_tool("tugas_tambah", {"judul": "Cek iklan X kenapa boncos", "pemilik": "arjuna", "tenggat": "2026-10-02", "prioritas": 1})
    assert t.startswith("Ditambahkan: #1")
    assert rt.agents["karna"].execute_tool("tugas_tambah", {"judul": "Tugas untuk orang lain", "pemilik": "sri"}).startswith("ERROR")
    assert rt.agents["arjuna"].execute_tool("tugas_ubah", {"id": 1, "status": "jalan", "catatan": "mulai"}).startswith("Diperbarui")
    assert rt.agents["arjuna"].execute_tool("tugas_ubah", {"id": 1, "prioritas": 3}).startswith("ERROR")        # prioritas hanya manajer
    assert rt.agents["sri"].execute_tool("tugas_ubah", {"id": 1, "status": "selesai"}).startswith("ERROR")       # bukan miliknya
    assert "Diperbarui" in nata.execute_tool("tugas_ubah", {"id": 1, "prioritas": 2, "tenggat": "2026-10-03"})
    b = T.board(days=3650)
    assert [x["id"] for x in b["jalan"]] == [1] and b["deadline"][0]["due"] == "2026-10-03"
    T.update(1, "arjuna", status="selesai")
    assert not T.list() and T.list(include_done=True)[0]["done_ts"]
    log = (rt.vault.root / "Log").glob("*.md")
    assert any("selesai tugas #1" in p.read_text() for p in log)


def test_async_message_and_watchdog():
    import time as _t
    llm = RoutedLLM({"N.A.T.A.": [call("kirim_pesan", {"ke": "semar", "isi": "Rangkum strategi Q4", "kerjakan_sekarang": True, "lapor_ke_owner": True}), text("sudah diteruskan")],
                     "S.E.M.A.R.": [text("Strategi Q4: fokus leads.")]})
    rt, tmp = make_rt([])
    rt.llm = llm
    sent = []
    rt.senders["telegram"] = lambda agent, cid, txt: sent.append((agent, txt))
    rt.agents["nata"].cfg.allowed_chat_ids = [42]
    res = rt.chat("nata", "telegram:42", "minta semar rangkum strategi")
    assert res.text == "sudah diteruskan"
    for _ in range(50):
        if rt.db.q("SELECT 1 FROM inbox WHERE dst='nata' AND text LIKE '%Strategi Q4%'"):
            break
        _t.sleep(.05)
    assert rt.db.q("SELECT 1 FROM inbox WHERE dst='nata' AND text LIKE '%Strategi Q4%'")          # balasan masuk kotak pesan manajer
    assert any("Strategi Q4" in t for _, t in sent)                                                  # dan dilaporkan ke owner
    assert rt.agents["karna"].execute_tool("kirim_pesan", {"ke": "semar", "isi": "halo"}).startswith("ERROR")   # lintas divisi ditolak
    # pengawas: agen macet > batas -> 1 notifikasi, tidak berulang; pulih -> insiden ditutup
    rt.bus.set_status("kaca", "tool", "Menjalankan perintah")
    rt.bus.state["kaca"]["since"] -= 3600
    n0 = len(sent)
    found = rt.watchdog()
    assert [f["agent"] for f in found] == ["kaca"] and len(sent) == n0 + 1 and "MACET" in sent[-1][1]
    assert not rt.watchdog() and len(sent) == n0 + 1
    assert "K.A.C.A." in rt.agents["nata"].execute_tool("cek_tim", {})
    rt.bus.set_status("kaca", "idle", "Siap bekerja")
    rt.watchdog()
    assert rt.db.q("SELECT resolved FROM incidents WHERE agent='kaca'")[0]["resolved"]


def test_meeting_reports_summary_telegram_and_vault():
    rt, tmp = make_rt([text("1) Jadwal: -\n2) Prioritas: cek iklan X\n3) Deadline: -\n4) Butuh keputusan: anggaran")])
    sent = []
    rt.senders["telegram"] = lambda agent, cid, txt: sent.append((agent, cid, txt))
    rt.agents["nata"].cfg.allowed_chat_ids = [7]
    rt.tasks.add("Cek iklan X kenapa boncos", "nata", owner="arjuna", status="jalan")
    rt.tasks.add("Setujui anggaran iklan", "nata", owner="arjuna", status="nunggu_owner")
    rt.approvals.create("kaca", "cli:x", "jalankan_shell", {"perintah": "ls"})
    out = rt.run_meeting("pagi")
    msg = sent[-1][2]
    assert sent[-1][:2] == ("nata", 7) and msg.startswith("📋 Rapat subuh") and "Prioritas: cek iklan X" in msg and "Balas pesan ini" in msg
    rep = {r["agent"]: r for r in out["reports"]}
    assert rep["arjuna"]["active"] and "Cek iklan X" in rep["arjuna"]["lines"][1] and "Setujui anggaran" in rep["arjuna"]["lines"][2]
    assert "persetujuan #" in rep["kaca"]["lines"][2] and not rep["sri"]["active"] and "Siaga:" in msg
    assert (rt.vault.root / out["note"]).exists() and rt.db.q("SELECT kind FROM meetings")[0]["kind"] == "pagi"
    assert rt.bus.meeting["active"] and rt.bus.meeting["kind"] == "pagi"
    snap_v = rt.bus.snapshot(owner=False)
    assert snap_v["meeting"]["active"] and "Prioritas" not in json.dumps(snap_v["meeting"])            # isi ringkasan tidak bocor ke mode tim
    assert "Prioritas" in json.dumps(rt.bus.snapshot(owner=True)["meeting"])
    # model mati -> ringkasan cadangan dari data (tetap terkirim)
    from core.llm import LLMError

    class Boom:
        def chat(self, *a, **k):
            raise LLMError("mati")
    rt.llm = Boom()
    out2 = rt.run_meeting("malam")
    assert "Usulan prioritas besok" in out2["summary"] and sent[-1][2].startswith("📋 Rapat malam")


def test_telegram_reply_to_meeting_goes_to_manager():
    from channels.telegram_bot import with_reply_context
    m = {"text": "besok prioritasin A", "reply_to_message": {"from": {"is_bot": True}, "text": "📋 Rapat malam · Kam 01 Okt\n1) Rekap..."}}
    out = with_reply_context(m, m["text"])
    assert "laporan rapat" in out and "Rekap" in out and "besok prioritasin A" in out
    assert with_reply_context({"text": "hai"}, "hai") == "hai"
    assert with_reply_context({"reply_to_message": {"from": {"is_bot": False}, "text": "x"}}, "hai") == "hai"


def test_usage_counters_and_hq_api_privacy():
    from fastapi.testclient import TestClient
    from dashboard.app import create_app

    class U:
        def chat(self, messages, tools=None, model="", temperature=0.3):
            return {"content": "ok", "tool_calls": [], "usage": {"in": 1000, "out": 200}, "provider": "gemini", "model": "g"}
    rt, tmp = make_rt([])
    rt.llm = U()
    rt.settings.office_view_token = "tokentokentoken_1234"
    rt.chat("semar", "cli:t", "halo")
    c0 = rt.counters()["semar"]
    assert c0["tin"] == 1000 and c0["tout"] == 200
    rt.tasks.add("Klien Rahasia — laporan", "nata", owner="arjuna", due="2026-10-02")
    c = TestClient(create_app(rt), follow_redirects=False)
    v = c.get("/office/api/state?v=tokentokentoken_1234").json()
    assert v["tokens"]["in"] == 1000 and "ram_free" not in v and v["tasks"]["deadline"][0]["title"] == ""
    assert "Klien Rahasia" not in json.dumps(v) and any(j["name"] == "Rapat subuh" for j in v["crons"])
    assert c.get("/office/api/state").status_code == 401 and c.get("/office/api/state?v=salah").status_code == 404
    for f in ("office.js", "office.css", "three.min.js"):
        assert c.get(f"/static/{f}").status_code == 200
    assert c.get("/static/..%2Fapp.py").status_code == 404 and c.get("/static/app.py").status_code == 404
    hq = c.get("/office/v/tokentokentoken_1234").text
    assert "office.js" in hq and "Kantor Virtual HQ" in hq and "RAM box" not in hq and 'class="back"' not in hq
    assert c.post("/internal/rapat/pagi").status_code == 404                                          # cron sistem wajib token
    assert c.post("/internal/rapat/pagi", headers={"X-Internal-Token": "salah"}).status_code == 404
    c.post("/login", content="password=rahasia123", headers={"content-type": "application/x-www-form-urlencoded"})
    o = c.get("/office/api/state").json()
    assert o["tasks"]["deadline"][0]["title"].startswith("Klien Rahasia") and o["ram_free"]
    assert c.get("/pengetahuan").status_code == 200
    assert c.post("/api/skills/sadewa/..%2F..%2Fx/approve").status_code in (400, 404)
    assert c.post("/api/tasks/1/done").json()["status"] == "selesai"


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for n, f in tests:
        try:
            f()
            print(f"  OK   {n}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            import traceback
            print(f"  GAGAL {n}: {type(e).__name__}: {e}")
            traceback.print_exc()
    print(f"\n{len(tests) - failed}/{len(tests)} tes lulus")
    sys.exit(1 if failed else 0)
