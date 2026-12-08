"""Demo Kantor Virtual tanpa 9Router/Telegram: menjalankan alur case sungguhan (modul workflow asli) dengan aktivitas simulasi.

  python tools/demo_office.py            # lalu buka http://127.0.0.1:8899/office/v/demo-token-demo-token
                                         # pemilik: http://127.0.0.1:8899/office (password: demo)
"""
from __future__ import annotations

import random
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import org  # noqa: E402
from core.config import Settings  # noqa: E402
from core.runtime import Runtime  # noqa: E402

TOKEN = "demo-token-demo-token"
EV = ["sumber demo | 2026-10-01 | data uji"]


def sleep(s: float) -> None:
    time.sleep(s)


class DemoLLM:
    """LLM tiruan untuk demo: ringkasan rapat instan + pencatatan token."""
    def chat(self, messages, tools=None, model="", temperature=0.3):
        return {"content": "1) Prioritas: kampanye leads Q4, perbaikan tracking form.\n2) Deadline: laporan iklan bulanan (3 hari).\n"
                           "3) Butuh keputusan owner: persetujuan anggaran iklan bulan depan.", "tool_calls": [],
                "usage": {"in": random.randint(2000, 9000), "out": random.randint(200, 900)}, "provider": "demo", "model": "demo"}


ARGS = {"http_get": ['{"url": "https://contoh.id/katalog"}', '{"url": "https://business.facebook.com/adsmanager"}'],
        "sheets_baca": ['{"sheet": "Leads Oktober"}', '{"sheet": "Performa iklan meta"}'],
        "tulis_file": ['{"path": "src/form.py"}', '{"path": "laporan/ringkas.md"}'], "baca_file": ['{"path": "src/api.py"}']}


def work(rt: Runtime, agent: str, session: str, task: str, tools: list[tuple[str, float]], final: str = "Selesai") -> None:
    bus = rt.bus
    bus.begin(agent, session, task)
    rt.db.x("INSERT INTO llm_usage(ts, agent, provider, model, tin, tout) VALUES (?,?,?,?,?,?)",
            (time.time(), agent, "demo", "demo", random.randint(3000, 30000), random.randint(300, 3000)))
    sleep(1.2)
    for t, d in tools:
        args = random.choice(ARGS.get(t, ["{}"]))
        bus.tool(agent, t, args)
        rt.db.audit(agent, session, "tool", f"{t} {args}")
        sleep(d)
    bus.end(agent, session, final)


def art(rt: Runtime, atype: str, **kw):
    owner = org.ARTIFACT_TYPES[atype]["owner"]
    a, _ = rt.wf.submit_artifact(owner, "C-0001", atype, f"Ringkasan {atype} (demo)", f"Isi demo untuk {atype}. " * 5,
                                 evidence=EV, confidence=0.85, **kw)
    return a


def accept(rt: Runtime, a: dict) -> None:
    rt.wf.review_artifact(org.reviewer_of(a["type"]), a["id"], True)


def story(rt: Runtime) -> None:
    bus, wf = rt.bus, rt.wf
    sleep(2)
    bus.begin("nata", "telegram:1", "Buka kampanye leads Q4")
    sleep(1.5)
    bus.tool("nata", "case_buat", "{}")
    wf.create_case("nata", "Kampanye leads Q4 (demo)", "20 lead berkualitas/bulan", 5_000_000, "Pemilik")
    sleep(1.5)
    bus.tool("nata", "case_pindah_status", "{}")
    wf.transition("nata", "C-0001", "DISCOVERY", "mandat lengkap")
    sleep(1.5)
    # paralel: Data & Riset menyelidiki, Infra menginventaris
    bus.handoff("nata", "nala", "Audit data dan bukti"); sleep(1)
    threading.Thread(target=work, args=(rt, "bima", "deleg:nata:x", "Inventaris sistem", [("baca_file", 3), ("serahkan_artefak", 2)]), daemon=True).start()
    bus.begin("nala", "deleg:nata:a", "Audit data"); sleep(1)
    bus.handoff("nala", "sadewa", "Ambil data publik"); sleep(.8)
    work(rt, "sadewa", "deleg:nala:b", "Ambil data", [("http_get", 3), ("tulis_file", 2), ("serahkan_artefak", 1.5)])
    accept(rt, art(rt, "dataset_manifest")); sleep(.5)
    work(rt, "nakula", "deleg:nala:c", "Segmentasi", [("sheets_baca", 3), ("serahkan_artefak", 1.5)])
    accept(rt, art(rt, "segment_definition")); sleep(.5)
    bus.tool("nala", "serahkan_artefak", "{}"); sleep(2)
    intel = art(rt, "intel_pack"); bus.end("nala", "deleg:nata:a", "Paket intelijen diserahkan")
    bus.tool("nata", "tinjau_artefak", "{}"); sleep(1.5); accept(rt, intel)
    bus.tool("nata", "case_pindah_status", "{}"); wf.transition("nata", "C-0001", "STRATEGY_READY", "bukti siap"); sleep(1.5)
    bus.handoff("nata", "semar", "Susun strategi"); sleep(1)
    bus.begin("semar", "deleg:nata:s", "Strategi"); sleep(1)
    bus.handoff("semar", "gareng", "KPI & unit ekonomi"); sleep(.8)
    work(rt, "gareng", "deleg:semar:g", "KPI", [("baca_artefak", 2.5), ("serahkan_artefak", 1.5)])
    accept(rt, art(rt, "goal_tree")); sleep(.5)
    bus.tool("semar", "serahkan_artefak", "{}"); sleep(2)
    sc = art(rt, "strategy_charter"); bus.end("semar", "deleg:nata:s", "Strategy charter diserahkan")
    accept(rt, sc); sleep(1)
    # gerbang manusia: N.A.T.A. berjalan ke meja Atasan
    versions = {"strategy_charter": "1.0.0", "goal_tree": "1.0.0"}
    aid = rt.approvals.create("nata", "telegram:1", "ajukan_gerbang", {"case_id": "C-0001", "gerbang": "strategi", "versi": versions, "anggaran": 3_000_000})
    bus.approval_requested("nata", aid, "ajukan_gerbang(strategi)")
    bus.end("nata", "telegram:1", "Menunggu persetujuan strategi")
    sleep(14)
    rt.approvals.claim(aid, "approved", "demo")
    wf.record_gate("C-0001", "strategi", versions, 3_000_000, "demo")
    bus.begin("nata", "telegram:1", "[SISTEM] disetujui"); sleep(1.5)
    wf.transition("nata", "C-0001", "SOLUTION_READY", "disetujui"); sleep(1.5)
    bus.end("nata", "telegram:1", "Case maju ke SOLUTION_READY")


def ambient(rt: Runtime) -> None:
    """Aktivitas acak agar kantor terlihat hidup."""
    names = [n for n in rt.agents if n != "nata"]
    tools = ["baca_artefak", "baca_file", "tulis_file", "http_get", "sheets_baca", "vault_cari", "serahkan_artefak", "cari_skill", "tugas_ubah"]
    while True:
        a = random.choice(names)
        threading.Thread(target=work, args=(rt, a, "deleg:nata:z", "Tugas demo", [(random.choice(tools), random.uniform(2, 4)) for _ in range(random.randint(1, 3))]), daemon=True).start()
        if random.random() < .18:
            b = random.choice(names)
            rt.bus.handoff(random.choice(["nata", "semar", "nala", "bima", "mada", "arjuna"]), b, "Minta bantuan")
        if random.random() < .12:
            rt.bus.begin("nata", "telegram:1", "Balas pemilik"); sleep(2); rt.bus.end("nata", "telegram:1", "Dibalas")
        sleep(random.uniform(4, 8))


def seed_tasks(rt: Runtime) -> None:
    today = rt.tasks.today()
    from datetime import timedelta
    d = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
    T = rt.tasks
    T.add("Klien 2 — spesifikasi landing page promo akhir bulan", "nata", owner="mada", due=d(1), status="jalan")
    T.add("Klien 1 — fitur export laporan ke Excel", "nata", owner="kaca", due=d(2), status="jalan")
    T.add("Klien 4 — laporan performa iklan bulanan", "nata", owner="arjuna", due=d(3))
    T.add("Klien 5 — 4 artikel SEO minggu ini", "nata", owner="wisang", due=d(5))
    T.add("Setujui budget iklan bulan depan", "nata", owner="owner", status="nunggu_owner")
    T.add("Konfirmasi jadwal rilis fitur baru", "nata", owner="owner", status="nunggu_owner")
    T.add("Template laporan otomatis per klien", "nata", owner="nala", status="ide")
    T.add("Rapikan dokumentasi server", "nata", owner="bima", status="ide")


def meetings(rt: Runtime) -> None:
    sleep(40)
    while True:
        rt.run_meeting("pagi" if random.random() < .5 else "malam", send=False)
        sleep(300)


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(ROOT / "agents", tmp / "agents")
    if (ROOT / "vault").exists():
        shutil.copytree(ROOT / "vault", tmp / "vault")
    st = Settings(db_path=tmp / "demo.db", agents_dir=tmp / "agents", dashboard_password="demo", dashboard_secret="d" * 32,
                  office_view_token=TOKEN, dashboard_port=8899, rapat_tampil_detik=60)
    rt = Runtime(st, llm=DemoLLM())
    seed_tasks(rt)

    def run() -> None:
        story(rt)
        ambient(rt)
    threading.Thread(target=meetings, args=(rt,), daemon=True).start()
    threading.Thread(target=run, daemon=True).start()
    import uvicorn
    from dashboard.app import create_app
    print(f"Demo tim (lihat-saja): http://127.0.0.1:8899/office/v/{TOKEN}\nPemilik: http://127.0.0.1:8899/office (password: demo)")
    uvicorn.run(create_app(rt), host="127.0.0.1", port=8899, log_level="warning")


if __name__ == "__main__":
    main()
