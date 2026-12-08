"""Alur kerja N.A.T.A.: case, artefak berkontrak, pemilik tunggal, tinjauan, dan gerbang persetujuan.

Semua aturan di sini DETERMINISTIK (kode, bukan prompt): model hanya mengusulkan; modul inilah yang menolak
penulisan artefak oleh bukan pemilik, memeriksa kontrak, menegakkan urutan fase, dan menguji syarat perpindahan status.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from typing import Callable

from . import org
from .db import DB

OnEvent = Callable[[str, str, str, str, str], None]   # (kind, agent, case_id, public, private)


class WorkflowError(Exception):
    """Pesan aman ditampilkan ke model/agen."""


def _j(v) -> str:
    return json.dumps(v, ensure_ascii=False)


def _snip(t, n=120) -> str:
    t = " ".join(str(t).split())
    return t if len(t) <= n else t[: n - 1] + "…"


class Workflow:
    def __init__(self, db: DB, on_event: OnEvent | None = None):
        self.db = db
        self.on_event: OnEvent = on_event or (lambda *a: None)

    # ------------------------------------------------------------ util
    def _emit(self, kind: str, agent: str, case_id: str, public: str, private: str = "") -> None:
        try:
            self.on_event(kind, agent, case_id, public, private or public)
        except Exception as e:  # noqa: BLE001 - jangan jatuhkan alur kerja karena tampilan
            self.db.audit(agent, "workflow", "event_error", str(e)[:200])

    def log(self, case_id: str, actor: str, event: str, detail: str = "") -> None:
        self.db.x("INSERT INTO case_log(case_id, ts, actor, event, detail) VALUES (?,?,?,?,?)",
                  (case_id, time.time(), actor, event, detail[:1500]))

    @staticmethod
    def _art(row: dict | None) -> dict | None:
        if not row:
            return None
        for k in ("input_ids", "assumptions", "evidence"):
            row[k] = json.loads(row[k] or "[]")
        return row

    # ------------------------------------------------------------ case
    def create_case(self, actor: str, title: str, objective: str, budget_limit, owner: str,
                    tenant_id: str = "default") -> dict:
        title, objective, owner = (title or "").strip(), (objective or "").strip(), (owner or "").strip()
        if not title or not objective or not owner:
            raise WorkflowError("title, objective, dan owner (penanggung jawab manusia) wajib diisi.")
        try:
            budget = float(budget_limit)
        except (TypeError, ValueError):
            raise WorkflowError("budget_limit harus angka (batas biaya total yang disetujui pemilik).")
        if budget < 0:
            raise WorkflowError("budget_limit tidak boleh negatif.")
        tenant = re.sub(r"[^A-Za-z0-9_-]", "", tenant_id or "default") or "default"
        seq = (self.db.q("SELECT COALESCE(MAX(seq),0) m FROM cases")[0]["m"]) + 1
        cid = f"C-{seq:04d}"
        now = time.time()
        self.db.x("INSERT INTO cases(id, seq, tenant_id, title, objective, budget_limit, owner, status, created, updated, status_since)"
                  " VALUES (?,?,?,?,?,?,?,?,?,?,?)", (cid, seq, tenant, title[:200], objective[:2000], budget, owner[:120], "INTAKE", now, now, now))
        self.log(cid, actor, "case_created", title)
        self.db.audit(actor, cid, "case_created", f"{cid} {title}")
        self._emit("case", actor, cid, f"Membuka case baru {cid}", f"Membuka case {cid}: {_snip(title)}")
        return self.get_case(cid)

    def get_case(self, cid: str) -> dict | None:
        rows = self.db.q("SELECT * FROM cases WHERE id=?", ((cid or "").strip().upper(),))
        return rows[0] if rows else None

    def need_case(self, cid: str) -> dict:
        c = self.get_case(cid)
        if not c:
            ids = ", ".join(r["id"] for r in self.db.q("SELECT id FROM cases ORDER BY seq DESC LIMIT 8")) or "(belum ada case)"
            raise WorkflowError(f"Case '{cid}' tidak ada. Case terbaru: {ids}")
        return c

    def list_cases(self, only_open: bool = False) -> list[dict]:
        rows = self.db.q("SELECT * FROM cases ORDER BY seq DESC LIMIT 100")
        return [r for r in rows if not only_open or r["status"] not in org.TERMINAL]

    # ------------------------------------------------------------ artefak
    def latest(self, case_id: str, atype: str) -> dict | None:
        rows = self.db.q("SELECT * FROM artifacts WHERE case_id=? AND type=? AND status!='superseded' ORDER BY vnum DESC LIMIT 1",
                         (case_id, atype))
        return self._art(rows[0]) if rows else None

    def get_artifact(self, aid) -> dict | None:
        try:
            rows = self.db.q("SELECT * FROM artifacts WHERE id=?", (int(aid),))
        except (TypeError, ValueError):
            return None
        return self._art(rows[0]) if rows else None

    def list_artifacts(self, case_id: str, include_old: bool = False) -> list[dict]:
        sql = "SELECT * FROM artifacts WHERE case_id=?" + ("" if include_old else " AND status!='superseded'") + " ORDER BY id"
        return [self._art(r) for r in self.db.q(sql, (case_id,))]

    def _effective_status(self, c: dict) -> str:
        return c["resume_status"] if c["status"] == "REWORK" and c["resume_status"] else c["status"]

    def submit_artifact(self, agent: str, case_id: str, atype: str, summary: str, body: str, input_ids=None,
                        assumptions=None, evidence=None, confidence=None, classification: str = "internal",
                        objective_id: str = "", critical_open=None) -> tuple[dict, str]:
        c = self.need_case(case_id)
        meta = org.ARTIFACT_TYPES.get(atype)
        if not meta:
            raise WorkflowError(f"Tipe artefak '{atype}' tidak dikenal. Tipe milik Anda: {', '.join(org.owned_types(agent)) or '(tidak ada)'}")
        if meta["owner"] != agent:        # PRD 2.1: satu pemilik tunggal per artefak
            self.db.audit(agent, c["id"], "jurisdiction_violation", f"mencoba menulis {atype} (milik {meta['owner']})")
            raise WorkflowError(f"DITOLAK: artefak '{atype}' hanya boleh ditulis oleh {org.BY_SLUG[meta['owner']]['alias']}. "
                                f"Anda dapat membacanya, atau mengembalikannya lewat kepala divisi dengan alasan terstruktur.")
        if c["status"] in org.TERMINAL or c["status"] == "BLOCKED":
            raise WorkflowError(f"Case {c['id']} berstatus {c['status']}; artefak baru tidak diterima.")
        eff = self._effective_status(c)
        if eff == "INTAKE":
            raise WorkflowError(f"Case {c['id']} masih INTAKE. Tunggu N.A.T.A. memindahkannya ke DISCOVERY.")
        if eff not in org.SUBMIT_PHASES[atype]:
            raise WorkflowError(f"'{atype}' belum/tidak boleh diserahkan pada status {c['status']}"
                                f"{' (kembali ke ' + eff + ')' if eff != c['status'] else ''}. "
                                f"Status yang diizinkan: {', '.join(sorted(org.SUBMIT_PHASES[atype], key=org.MAIN_STATES.index))}.")
        summary, body = (summary or "").strip(), (body or "").strip()
        if not summary or len(summary) > 400:
            raise WorkflowError("ringkasan wajib diisi (maks 400 karakter).")
        if len(body) < 40:
            raise WorkflowError("isi artefak terlalu pendek (min. 40 karakter); tulis isi lengkap sesuai deliverable.")
        if len(body) > 60_000:
            raise WorkflowError("isi artefak terlalu panjang (maks 60.000 karakter); ringkas atau pecah.")
        try:
            conf = float(confidence)
        except (TypeError, ValueError):
            raise WorkflowError("keyakinan wajib angka 0..1.")
        if not 0 <= conf <= 1:
            raise WorkflowError("keyakinan harus di antara 0 dan 1.")
        if classification not in org.CLASSIFICATIONS:
            raise WorkflowError(f"klasifikasi harus salah satu: {', '.join(org.CLASSIFICATIONS)}.")
        assumptions = [str(x).strip() for x in (assumptions or []) if str(x).strip()]
        evidence = [str(x).strip() for x in (evidence or []) if str(x).strip()]
        if not evidence and not assumptions:
            raise WorkflowError("Wajib ada bukti (sumber | waktu | cakupan) ATAU asumsi berlabel. Klaim tanpa bukti harus ditulis sebagai asumsi.")
        if conf >= 0.8 and not evidence:
            raise WorkflowError("keyakinan >= 0.8 mensyaratkan minimal satu rujukan bukti.")
        ids = []
        for x in (input_ids or []):
            a = self.get_artifact(x)
            if not a or a["case_id"] != c["id"]:
                raise WorkflowError(f"input artefak #{x} tidak ada di case {c['id']}.")
            ids.append(a["id"])
        crit = None
        if atype == "reliability_report":
            if critical_open is None:
                raise WorkflowError("reliability_report wajib menyertakan temuan_kritis_terbuka (angka, 0 bila tidak ada).")
            try:
                crit = int(critical_open)
            except (TypeError, ValueError):
                raise WorkflowError("temuan_kritis_terbuka harus bilangan bulat.")
        h = hashlib.sha256(_j([summary, body, ids, assumptions, evidence, crit]).encode()).hexdigest()
        cur = self.latest(c["id"], atype)
        if cur and cur["content_hash"] == h:
            return cur, f"Tidak ada perubahan; artefak #{cur['id']} v{cur['version']} sudah ada (status {cur['status']})."
        vnum = (cur["vnum"] if cur else 0) + 1
        version = f"1.{vnum - 1}.0"
        status = "escalated" if conf < org.CONFIDENCE_ESCALATE else "submitted"
        idem = f"{c['tenant_id']}-{c['id']}-{atype}-{version}"
        self.db.x("UPDATE artifacts SET status='superseded' WHERE case_id=? AND type=? AND status!='superseded'", (c["id"], atype))
        aid = self.db.x(
            "INSERT INTO artifacts(case_id, type, version, vnum, producer, division, summary, body, input_ids, assumptions, evidence,"
            " confidence, classification, objective_id, critical_open, status, content_hash, idem_key, created)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (c["id"], atype, version, vnum, agent, org.BY_SLUG[agent]["division"], summary, body, _j(ids), _j(assumptions), _j(evidence),
             conf, classification, (objective_id or "")[:80], crit, status, h, idem, time.time())).lastrowid
        art = self.get_artifact(aid)
        label = meta["label"]
        self.log(c["id"], agent, "artifact_submitted", f"#{aid} {atype} v{version} ({status})")
        self.db.audit(agent, c["id"], "artifact_submitted", f"#{aid} {atype} v{version} conf={conf} status={status}")
        self._emit("artifact", agent, c["id"], f"Menyerahkan {label} v{version}",
                   f"Menyerahkan {label} v{version} (#{aid}, case {c['id']}): {_snip(summary, 90)}")
        msg = f"Artefak #{aid} {atype} v{version} diserahkan (status {status}) ke {org.BY_SLUG[org.reviewer_of(atype)]['alias']} untuk ditinjau."

        # Simpan file fisik artefak ke Artifact/<YYYY-MM-DD>/
        try:
            from .config import ROOT, get_daily_artifact_dir
            daily_dir = get_daily_artifact_dir(ROOT)
            file_name = f"{c['id']}_{atype}_v{version}.md"
            art_file = daily_dir / file_name
            producer_alias = org.BY_SLUG.get(agent, {}).get("alias", agent)
            div_name = org.BY_SLUG.get(agent, {}).get("division", "")
            doc_content = (
                f"# {meta['label']} (v{version})\n\n"
                f"- **Case ID:** {c['id']} — {c['title']}\n"
                f"- **Tipe:** {atype}\n"
                f"- **Versi:** {version}\n"
                f"- **Pembuat:** {agent} ({producer_alias})\n"
                f"- **Divisi:** {div_name}\n"
                f"- **Status:** {status}\n"
                f"- **Keyakinan:** {conf:.2f}\n"
                f"- **Klasifikasi:** {classification}\n"
                f"- **Ringkasan:** {summary}\n"
                f"- **Input Artefak:** {ids}\n"
                f"- **Bukti:** {json.dumps(evidence, ensure_ascii=False)}\n"
                f"- **Asumsi:** {json.dumps(assumptions, ensure_ascii=False)}\n\n"
                f"---\n\n"
                f"{body}\n"
            )
            art_file.write_text(doc_content, encoding="utf-8")

            # Buat juga dokumen Word (.docx) secara otomatis
            docx_name = f"{c['id']}_{atype}_v{version}.docx"
            docx_file = daily_dir / docx_name
            try:
                from .office_docs import markdown_to_docx
                markdown_to_docx(doc_content, docx_file, title=f"{meta['label']} (v{version})")
            except Exception as e_docx:
                self.db.audit(agent, c["id"], "artifact_docx_error", str(e_docx)[:200])

            # Jika konten berisi tabel atau data, otomatis buat juga spreadsheet Excel (.xlsx)
            if ("|" in body and "-|-" in body) or "\n" in body and "," in body:
                xlsx_name = f"{c['id']}_{atype}_v{version}.xlsx"
                xlsx_file = daily_dir / xlsx_name
                try:
                    from .office_docs import csv_or_table_to_xlsx
                    csv_or_table_to_xlsx(body, xlsx_file, sheet_name=meta.get("label", atype)[:30])
                except Exception as e_xlsx:
                    self.db.audit(agent, c["id"], "artifact_xlsx_error", str(e_xlsx)[:200])

            msg += f"\nFile tersimpan di: Artifact/{daily_dir.name}/{file_name} (lengkap dengan format .docx)"
        except Exception as e:
            self.db.audit(agent, c["id"], "artifact_file_error", str(e)[:200])

        if status == "escalated":
            msg = (f"Artefak #{aid} {atype} v{version} tersimpan tetapi keyakinan {conf:.2f} < {org.CONFIDENCE_ESCALATE}: "
                   "DIESKALASI ke manusia dan belum bisa diterima. Tambahkan bukti lalu serahkan versi baru, atau tunggu keputusan manusia.")
            self._emit("escalation", agent, c["id"], f"{label} dieskalasi ke manusia (keyakinan rendah)",
                       f"{label} #{aid} case {c['id']} dieskalasi: keyakinan {conf:.2f}")
        revert = self._revision_invalidates(c, atype, agent)
        if revert:
            msg += " " + revert
        return art, msg

    def _revision_invalidates(self, c: dict, atype: str, agent: str) -> str:
        """Revisi material membatalkan persetujuan dan mengembalikan case ke gerbang yang sesuai (PRD 5.3)."""
        c = self.get_case(c["id"])
        for gate, g in org.GATES.items():
            if atype not in g["types"]:
                continue
            rows = self.db.q("SELECT id FROM case_gates WHERE case_id=? AND gate=?", (c["id"], gate))
            if not rows:
                continue
            ok, _ = self.gate_check(c, gate)
            if ok:
                continue
            late = {"strategi": org.MAIN_STATES[org.MAIN_STATES.index("SOLUTION_READY"):],
                    "aktivasi": ["ACTIVE", "MEASURING"]}[gate]
            if c["status"] in late:
                back = {"strategi": "STRATEGY_READY", "aktivasi": "PENDING_APPROVAL"}[gate]
                self.db.x("UPDATE cases SET status='REWORK', resume_status=?, updated=?, status_since=? WHERE id=?",
                          (back, time.time(), time.time(), c["id"]))
                self.log(c["id"], agent, "approval_invalidated", f"revisi {atype} membatalkan persetujuan {gate}")
                self.db.audit(agent, c["id"], "approval_invalidated", f"{gate}: revisi {atype}")
                self._emit("case", agent, c["id"], f"Case {c['id']}: persetujuan {gate} batal karena revisi → REWORK",
                           f"Case {c['id']}: revisi {atype} membatalkan persetujuan {gate}; kembali ke {back}")
                self._emit("escalation", agent, c["id"], f"Persetujuan {gate} dibatalkan oleh revisi material",
                           f"Case {c['id']}: persetujuan {gate} batal (revisi {atype}); perlu persetujuan ulang")
                return f"PERHATIAN: revisi ini membatalkan persetujuan '{gate}'; case dikembalikan ke REWORK (perlu persetujuan ulang)."
        return ""

    def review_artifact(self, reviewer: str, aid, accept: bool, note: str = "") -> str:
        a = self.get_artifact(aid)
        if not a:
            raise WorkflowError(f"Artefak #{aid} tidak ada.")
        expected = org.reviewer_of(a["type"])
        if reviewer != expected:
            self.db.audit(reviewer, a["case_id"], "jurisdiction_violation", f"mencoba meninjau #{a['id']} {a['type']} (peninjau: {expected})")
            raise WorkflowError(f"DITOLAK: {a['type']} ditinjau oleh {org.BY_SLUG[expected]['alias']}, bukan Anda.")
        if a["status"] == "escalated":
            raise WorkflowError(f"#{a['id']} dieskalasi (keyakinan rendah); hanya manusia yang dapat memutuskan lewat dashboard Case.")
        if a["status"] != "submitted":
            raise WorkflowError(f"#{a['id']} berstatus {a['status']}; hanya yang 'submitted' (versi terbaru) yang dapat ditinjau.")
        if not accept and not (note or "").strip():
            raise WorkflowError("Mengembalikan artefak wajib menyertakan alasan terstruktur (apa yang kurang/salah dan bukti).")
        st = "accepted" if accept else "returned"
        self.db.x("UPDATE artifacts SET status=?, review_by=?, review_note=?, reviewed=? WHERE id=?",
                  (st, reviewer, (note or "")[:1500], time.time(), a["id"]))
        label = org.ARTIFACT_TYPES[a["type"]]["label"]
        self.log(a["case_id"], reviewer, f"artifact_{st}", f"#{a['id']} {a['type']} v{a['version']}: {note}")
        self.db.audit(reviewer, a["case_id"], f"artifact_{st}", f"#{a['id']} {a['type']} v{a['version']}")
        self._emit("artifact", reviewer, a["case_id"],
                   f"{'Menerima' if accept else 'Mengembalikan'} {label} v{a['version']}" + ("" if accept else " untuk revisi"),
                   f"{'Menerima' if accept else 'Mengembalikan'} {label} #{a['id']}: {_snip(note, 100)}")
        return f"Artefak #{a['id']} {a['type']} v{a['version']} → {st}."

    def resolve_escalation(self, aid, accept: bool, by: str, note: str = "") -> str:
        """Keputusan manusia atas artefak berkeyakinan rendah (dipanggil dari dashboard)."""
        a = self.get_artifact(aid)
        if not a or a["status"] != "escalated":
            return "Artefak tidak ada atau tidak sedang dieskalasi."
        st = "accepted" if accept else "returned"
        self.db.x("UPDATE artifacts SET status=?, review_by=?, review_note=?, reviewed=? WHERE id=? AND status='escalated'",
                  (st, by, (note or "keputusan manusia")[:500], time.time(), a["id"]))
        self.log(a["case_id"], by, f"escalation_{st}", f"#{a['id']} {a['type']}")
        self.db.audit(by, a["case_id"], f"escalation_{st}", f"#{a['id']} {a['type']} v{a['version']}")
        self._emit("artifact", "manusia", a["case_id"], f"Keputusan manusia atas {org.ARTIFACT_TYPES[a['type']]['label']}: {st}",
                   f"Keputusan manusia ({by}) atas #{a['id']}: {st}")
        return f"Artefak #{a['id']} → {st}."

    # ------------------------------------------------------------ gerbang manusia
    def gate_check(self, c: dict, gate: str) -> tuple[bool, str]:
        rows = self.db.q("SELECT * FROM case_gates WHERE case_id=? AND gate=? ORDER BY id DESC LIMIT 1", (c["id"], gate))
        if not rows:
            return False, f"belum ada persetujuan manusia untuk gerbang '{gate}'"
        g = rows[0]
        if g["expires"] < time.time():
            return False, f"persetujuan '{gate}' sudah kedaluwarsa; ajukan ulang"
        for t, v in json.loads(g["versions"]).items():
            cur = self.latest(c["id"], t)
            if not cur or cur["version"] != v or cur["status"] != "accepted":
                return False, f"{t} berubah (sekarang {cur['version'] if cur else 'tidak ada'}, disetujui v{v}); persetujuan batal"
        if g["budget"] > c["budget_limit"]:
            return False, "anggaran yang disetujui melebihi batas case"
        return True, f"disetujui oleh {g['approved_by']}"

    def precheck_gate(self, case_id: str, gate: str, versions: dict, budget) -> str | None:
        """Dijalankan SEBELUM permintaan persetujuan dibuat agar manusia tidak menyetujui hal yang tidak valid."""
        try:
            c = self.need_case(case_id)
        except WorkflowError as e:
            return str(e)
        g = org.GATES.get(gate)
        if not g:
            return f"gerbang tidak dikenal; pilihan: {', '.join(org.GATES)}"
        if c["status"] != g["at"]:
            return f"gerbang '{gate}' hanya diajukan saat case berstatus {g['at']} (sekarang {c['status']})."
        try:
            b = float(budget)
        except (TypeError, ValueError):
            return "anggaran (batas belanja yang diminta) wajib angka."
        if b < 0 or b > c["budget_limit"]:
            return f"anggaran {b:,.0f} melebihi batas case {c['budget_limit']:,.0f} atau negatif."
        versions = versions or {}
        for t in g["types"]:
            cur = self.latest(c["id"], t)
            if not cur or cur["status"] != "accepted":
                return f"{t} belum diterima peninjau (status: {cur['status'] if cur else 'belum ada'})."
            if versions.get(t) != cur["version"]:
                return f"versi {t} harus persis versi terbaru yang diterima: {cur['version']} (Anda menulis {versions.get(t)})."
        if gate == "aktivasi":
            pc = self.latest(c["id"], "policy_checklist")
            if not pc or pc["status"] != "accepted":
                return "policy_checklist belum diterima."
        return None

    def record_gate(self, case_id: str, gate: str, versions: dict, budget, by: str) -> str:
        """Dipanggil HANYA setelah manusia menyetujui (lewat antrean persetujuan)."""
        err = self.precheck_gate(case_id, gate, versions, budget)
        if err:
            return f"ERROR: persetujuan tidak dapat dicatat: {err}"
        ttl = org.GATE_TTL_DAYS * 86400
        now = time.time()
        self.db.x("INSERT INTO case_gates(case_id, gate, versions, budget, approved_by, ts, expires) VALUES (?,?,?,?,?,?,?)",
                  (case_id, gate, _j(versions), float(budget), by or "manusia", now, now + ttl))
        self.log(case_id, by or "manusia", "gate_approved", f"{gate} {versions} anggaran {budget}")
        self.db.audit(by or "manusia", case_id, "gate_approved", f"{gate} {versions} anggaran {budget}")
        self._emit("gate", "manusia", case_id, f"Persetujuan manusia untuk gerbang {gate} dicatat",
                   f"Persetujuan {gate} case {case_id} oleh {by}, anggaran {float(budget):,.0f}")
        return f"Persetujuan gerbang '{gate}' dicatat (berlaku {org.GATE_TTL_DAYS} hari, terikat versi {versions}). Case boleh dipindah ke status berikutnya."

    # ------------------------------------------------------------ status
    def requirements(self, c: dict, target: str) -> list[tuple[bool, str]]:
        def acc(t):
            a = self.latest(c["id"], t)
            return (bool(a) and a["status"] == "accepted",
                    f"{t} diterima peninjau" + ("" if a and a["status"] == "accepted" else f" (sekarang: {a['status'] + ' v' + a['version'] if a else 'belum ada'})"))
        out: list[tuple[bool, str]] = []
        if target == "DISCOVERY":
            out.append((bool(c["objective"] and c["owner"] and c["budget_limit"] is not None), "mandat lengkap (tujuan, batas biaya, penanggung jawab)"))
        elif target == "STRATEGY_READY":
            out.append(acc("intel_pack"))
        elif target == "SOLUTION_READY":
            out += [acc("strategy_charter"), acc("goal_tree")]
            ok, why = self.gate_check(c, "strategi")
            out.append((ok, f"persetujuan manusia gerbang 'strategi': {why}"))
        elif target == "BUILD_READY":
            out += [acc("funnel_spec"), acc("api_spec"), acc("architecture_design")]
        elif target == "VALIDATED":
            out.append(acc("service_code_package"))
            r = self.latest(c["id"], "reliability_report")
            ok = bool(r) and r["status"] == "accepted" and r["critical_open"] == 0
            out.append((ok, "reliability_report diterima dengan 0 temuan kritis terbuka"
                        + ("" if ok else f" (sekarang: {('v' + r['version'] + ', ' + r['status'] + ', kritis=' + str(r['critical_open'])) if r else 'belum ada'})")))
        elif target == "PENDING_APPROVAL":
            out += [acc("activation_plan"), acc("policy_checklist")]
        elif target == "ACTIVE":
            ok, why = self.gate_check(c, "aktivasi")
            out.append((ok, f"persetujuan manusia gerbang 'aktivasi': {why}"))
        elif target == "MEASURING":
            out.append((c["status"] == "ACTIVE", "case sedang ACTIVE"))
        elif target == "CLOSED":
            j = self.latest(c["id"], "journey_report")
            ok = bool(j) and j["status"] == "accepted" and j["created"] > (c["active_since"] or 0)
            out.append((ok, "journey_report hasil pengukuran (dibuat setelah aktivasi) diterima"))
        return out

    def transition(self, actor: str, case_id: str, target: str, reason: str = "") -> str:
        if actor != org.ORCHESTRATOR:
            self.db.audit(actor, case_id, "jurisdiction_violation", f"mencoba memindahkan status ke {target}")
            raise WorkflowError("Hanya N.A.T.A. yang boleh memindahkan status case.")
        c = self.need_case(case_id)
        target = (target or "").strip().upper()
        cur = c["status"]
        if target not in org.MAIN_STATES + org.SIDE_STATES:
            raise WorkflowError(f"Status tidak dikenal. Pilihan: {', '.join(org.MAIN_STATES + org.SIDE_STATES)}")
        if cur in org.TERMINAL:
            raise WorkflowError(f"Case {c['id']} sudah {cur} (final).")
        if target == cur:
            raise WorkflowError(f"Case sudah berstatus {cur}.")
        if target in org.SIDE_STATES and not (reason or "").strip():
            raise WorkflowError(f"Pindah ke {target} wajib menyertakan alasan.")
        resume = c["resume_status"]
        set_resume = None
        if target == "CANCELLED":
            pass
        elif target == "ROLLED_BACK":
            if cur not in ("VALIDATED", "PENDING_APPROVAL", "ACTIVE", "MEASURING", "REWORK", "BLOCKED"):
                raise WorkflowError("ROLLED_BACK hanya untuk case yang sudah mencapai tahap validasi/aktivasi.")
        elif target == "BLOCKED":
            if cur == "BLOCKED":
                raise WorkflowError("Case sudah BLOCKED.")
            set_resume = resume if cur == "REWORK" and resume else cur
        elif target == "REWORK":
            if cur in ("INTAKE", "BLOCKED"):
                raise WorkflowError("REWORK tidak berlaku dari INTAKE/BLOCKED.")
            set_resume = resume if cur == "BLOCKED" and resume else cur
        elif cur in ("BLOCKED", "REWORK"):
            if target == "INTAKE" or org.MAIN_STATES.index(target) > org.MAIN_STATES.index(resume or "DISCOVERY"):
                raise WorkflowError(f"Dari {cur} hanya boleh kembali ke {resume} atau status sebelumnya (syarat diuji ulang).")
            self._need(c, target)
        else:
            if org.next_state(cur) != target:
                raise WorkflowError(f"Dari {cur} hanya boleh maju ke {org.next_state(cur) or '(tidak ada)'} (atau BLOCKED/REWORK/CANCELLED). Tidak boleh melompat.")
            self._need(c, target)
        now = time.time()
        sets = "status=?, updated=?, status_since=?, resume_status=?"
        args = [target, now, now, set_resume if set_resume else (None if target in org.MAIN_STATES else resume)]
        if target == "ACTIVE":
            sets += ", active_since=?"
            args.append(now)
        self.db.x(f"UPDATE cases SET {sets} WHERE id=?", (*args, c["id"]))
        self.log(c["id"], actor, "status_changed", f"{cur} → {target}: {reason}")
        self.db.audit(actor, c["id"], "status_changed", f"{c['id']} {cur} → {target}: {reason[:200]}")
        self._emit("case", actor, c["id"], f"Case {c['id']}: {cur} → {target}", f"Case {c['id']} ({_snip(c['title'], 50)}): {cur} → {target}. {_snip(reason, 80)}")
        return f"Case {c['id']} dipindah: {cur} → {target}."

    def _need(self, c: dict, target: str) -> None:
        bad = [t for ok, t in self.requirements(c, target) if not ok]
        if bad:
            raise WorkflowError(f"Belum bisa ke {target}. Syarat belum terpenuhi:\n- " + "\n- ".join(bad))

    # ------------------------------------------------------------ ringkasan untuk agen
    def describe(self, case_id: str) -> str:
        c = self.need_case(case_id)
        lines = [f"Case {c['id']} [{c['status']}]{' (kembali ke ' + c['resume_status'] + ')' if c['resume_status'] and c['status'] in ('REWORK', 'BLOCKED') else ''} — {c['title']}",
                 f"Tujuan: {c['objective']}", f"Batas biaya: {c['budget_limit']:,.0f} | Penanggung jawab manusia: {c['owner']} | Tenant: {c['tenant_id']}",
                 "Artefak (versi terbaru):"]
        arts = self.list_artifacts(c["id"])
        for a in arts:
            lines.append(f"  #{a['id']} {a['type']} v{a['version']} oleh {a['producer']} [{a['status']}] keyakinan {a['confidence']:.2f} — {_snip(a['summary'], 90)}")
        if not arts:
            lines.append("  (belum ada)")
        for gate in org.GATES:
            ok, why = self.gate_check(c, gate)
            lines.append(f"Gerbang {gate}: {'VALID' if ok else 'belum valid'} — {why}")
        nxt = org.next_state(c["status"]) if c["status"] in org.MAIN_STATES else (c["resume_status"] or None)
        if nxt:
            lines.append(f"Syarat menuju {nxt}:")
            for ok, t in self.requirements(c, nxt):
                lines.append(f"  [{'x' if ok else ' '}] {t}")
        return "\n".join(lines)
