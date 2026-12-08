"""Penjadwal (cron) internal: tugas terjadwal per agen, rapat subuh/malam, dan pengawas macet/crash.

Ingin pakai cron sistem? Set RAPAT_PAGI= dan RAPAT_MALAM= kosong, lalu di crontab VPS:
  30 4 * * *  cd /opt/karyawan-ai && docker compose exec -T app python run.py rapat pagi
  0 21 * * *  cd /opt/karyawan-ai && docker compose exec -T app python run.py rapat malam
"""
from __future__ import annotations

from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from .runtime import Runtime

LABELS = {"rapat:pagi": "Rapat subuh", "rapat:malam": "Rapat malam", "watchdog": "Pengawas macet/crash"}


def build_scheduler(rt: Runtime) -> BackgroundScheduler:
    tz = rt.settings.timezone
    sched = BackgroundScheduler(timezone=tz)
    for name, agent in rt.agents.items():
        for sc in agent.cfg.schedules:
            sname, cron, prompt = sc.get("name"), sc.get("cron"), sc.get("prompt")
            if not (sname and cron and prompt):
                raise ValueError(f"Jadwal tidak lengkap di agen '{name}': {sc}")
            sched.add_job(_run_job, CronTrigger.from_crontab(cron, timezone=tz),
                          args=[rt, name, sname, prompt], id=f"{name}:{sname}",
                          misfire_grace_time=600, coalesce=True, max_instances=1)
    for kind, cron in (("pagi", rt.settings.rapat_pagi), ("malam", rt.settings.rapat_malam)):
        if cron and cron.strip():
            sched.add_job(_run_meeting, CronTrigger.from_crontab(cron, timezone=tz), args=[rt, kind], id=f"rapat:{kind}",
                          misfire_grace_time=1800, coalesce=True, max_instances=1)
    sched.add_job(rt.watchdog, IntervalTrigger(minutes=2), id="watchdog", coalesce=True, max_instances=1)
    rt.scheduler = sched
    return sched


AGENT_COLORS = {
    "ming": "#ea580c",
    "hao": "#2563eb",
    "kai": "#06b6d4",
    "jun": "#10b981",
    "feng": "#8b5cf6",
}


def schedule_list(rt: Runtime) -> list[dict]:
    """Daftar jadwal + waktu berikutnya (untuk panel Cron, Kalender Papan, & 'Rapat berikutnya')."""
    out = []
    now = datetime.now(rt.tz)

    # Buat lookup schedule dari config tiap agen
    agent_sched_lookup = {}
    for n, a in rt.agents.items():
        for s in a.cfg.schedules:
            agent_sched_lookup[f"{n}:{s.get('name')}"] = s

    if rt.scheduler is not None:
        for j in rt.scheduler.get_jobs():
            jid = j.id
            nxt = getattr(j, "next_run_time", None)
            if not nxt and hasattr(j, "trigger"):
                try:
                    nxt = j.trigger.get_next_fire_time(None, now)
                except Exception:
                    nxt = None
            agent = ""
            agent_alias = ""
            agent_color = "#64748b"
            prompt = ""
            raw_cron = ""
            job_type = "agent_cron"

            if jid.startswith("rapat:"):
                kind = jid.split(":", 1)[1]
                job_type = "meeting"
                agent_alias = "Rapat Tim"
                agent_color = "#f59e0b"
                raw_cron = rt.settings.rapat_pagi if kind == "pagi" else rt.settings.rapat_malam
                prompt = f"Rapat sinkronisasi harian ({kind}) seluruh karyawan AI dan pemilik."
            elif jid == "watchdog":
                job_type = "watchdog"
                agent_alias = "Sistem"
                agent_color = "#64748b"
                raw_cron = "*/2 * * * *"
                prompt = "Pengawas otomatis sistem untuk mendeteksi agen macet."
            elif ":" in jid:
                agent = jid.split(":", 1)[0]
                agent_alias = rt.alias(agent)
                agent_color = AGENT_COLORS.get(agent) or getattr(rt.agents[agent].cfg, "office_color", "") or "#2563eb"
                sc = agent_sched_lookup.get(jid, {})
                raw_cron = sc.get("cron", "")
                prompt = sc.get("prompt", "")

            label = LABELS.get(jid, jid.replace(":", " · "))
            out.append({
                "id": jid,
                "name": label,
                "agent": agent,
                "agent_alias": agent_alias,
                "agent_color": agent_color,
                "cron": raw_cron or str(j.trigger),
                "prompt": prompt,
                "next": nxt.timestamp() if nxt else None,
                "type": job_type,
            })
    else:   # tanpa penjadwal berjalan (tes/demo): hitung dari konfigurasi
        items = [(f"rapat:{k}", c) for k, c in (("pagi", rt.settings.rapat_pagi), ("malam", rt.settings.rapat_malam)) if c]
        items += [(f"{n}:{s.get('name')}", s.get("cron")) for n, a in rt.agents.items() for s in a.cfg.schedules]
        for jid, cron in items:
            agent = ""
            agent_alias = ""
            agent_color = "#64748b"
            prompt = ""
            job_type = "agent_cron"

            if jid.startswith("rapat:"):
                kind = jid.split(":", 1)[1]
                job_type = "meeting"
                agent_alias = "Rapat Tim"
                agent_color = "#f59e0b"
                prompt = f"Rapat sinkronisasi harian ({kind}) seluruh tim."
            elif ":" in jid:
                agent = jid.split(":", 1)[0]
                agent_alias = rt.alias(agent)
                agent_color = AGENT_COLORS.get(agent) or "#2563eb"
                sc = agent_sched_lookup.get(jid, {})
                prompt = sc.get("prompt", "")

            try:
                nxt = CronTrigger.from_crontab(cron, timezone=rt.settings.timezone).get_next_fire_time(None, now)
            except Exception:  # noqa: BLE001
                nxt = None
            out.append({
                "id": jid,
                "name": LABELS.get(jid, jid.replace(":", " · ")),
                "agent": agent,
                "agent_alias": agent_alias,
                "agent_color": agent_color,
                "next": nxt.timestamp() if nxt else None,
                "cron": cron,
                "prompt": prompt,
                "type": job_type,
            })
        out.append({
            "id": "watchdog",
            "name": LABELS["watchdog"],
            "agent": "system",
            "agent_alias": "Sistem",
            "agent_color": "#64748b",
            "next": None,
            "cron": "tiap 2 menit",
            "prompt": "Pengawas otomatis sistem.",
            "type": "watchdog"
        })
    return sorted(out, key=lambda x: x["next"] or 9e12)


def trigger_job(rt: Runtime, job_id: str) -> dict:
    """Memicu eksekusi langsung sebuah cron job secara manual."""
    import threading
    if job_id.startswith("rapat:"):
        kind = job_id.split(":", 1)[1]
        threading.Thread(target=_run_meeting, args=[rt, kind], daemon=True).start()
        return {"ok": True, "message": f"Rapat '{kind}' sedang dijalankan di latar belakang."}
    elif job_id == "watchdog":
        threading.Thread(target=rt.watchdog, daemon=True).start()
        return {"ok": True, "message": "Watchdog pengawas sedang dijalankan."}
    elif ":" in job_id:
        agent, sname = job_id.split(":", 1)
        if agent not in rt.agents:
            raise ValueError(f"Agen '{agent}' tidak ditemukan.")
        sched_cfg = next((s for s in rt.agents[agent].cfg.schedules if s.get("name") == sname), None)
        prompt = sched_cfg.get("prompt", "") if sched_cfg else f"Jalankan tugas rutin {sname}"
        threading.Thread(target=_run_job, args=[rt, agent, sname, prompt], daemon=True).start()
        return {"ok": True, "message": f"Tugas rutin '{sname}' untuk {rt.alias(agent)} sedang dijalankan!"}
    raise ValueError(f"Job ID '{job_id}' tidak dikenal.")


def add_agent_schedule(rt: Runtime, agent: str, sname: str, cron_str: str, prompt: str) -> dict:
    """Menambahkan jadwal cron baru untuk agen dan menyimpannya di config.yaml serta scheduler aktif."""
    if agent not in rt.agents:
        raise ValueError(f"Agen '{agent}' tidak ditemukan.")
    # Validasi sintaks crontab
    tz = rt.settings.timezone
    trigger = CronTrigger.from_crontab(cron_str, timezone=tz)

    ag = rt.agents[agent]
    import yaml
    cfg_file = ag.cfg.dir / "config.yaml"
    raw = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}
    schedules = raw.get("schedules") or []
    # Replace or append
    schedules = [s for s in schedules if s.get("name") != sname]
    schedules.append({"name": sname, "cron": cron_str, "prompt": prompt})
    raw["schedules"] = schedules
    cfg_file.write_text(yaml.safe_dump(raw, sort_keys=False, allow_unicode=True), encoding="utf-8")
    ag.cfg.schedules = schedules

    # Registrasikan ke scheduler aktif bila sedang berjalan
    if rt.scheduler is not None:
        jid = f"{agent}:{sname}"
        try:
            rt.scheduler.remove_job(jid)
        except Exception:
            pass
        rt.scheduler.add_job(_run_job, trigger, args=[rt, agent, sname, prompt], id=jid,
                             misfire_grace_time=600, coalesce=True, max_instances=1)
    return {"ok": True, "message": f"Jadwal '{sname}' berhasil disimpan dan diaktifkan untuk {rt.alias(agent)}."}


def _run_meeting(rt: Runtime, kind: str) -> None:
    try:
        rt.run_meeting(kind)
    except Exception as e:  # noqa: BLE001
        rt.db.audit(rt.orchestrator, f"rapat:{kind}", "meeting_error", f"{type(e).__name__}: {e}")


def _run_job(rt: Runtime, agent: str, sname: str, prompt: str) -> None:
    session = f"cron:{sname}"
    try:
        rt.agents[agent].reset_session(session)  # tiap eksekusi mulai bersih; ingatan ada di memori
        rt.db.audit(agent, session, "cron_start", prompt[:200])
        res = rt.chat(agent, session, prompt)
        rt.deliver(agent, session, res.text)
    except Exception as e:  # noqa: BLE001
        rt.db.audit(agent, session, "cron_error", f"{type(e).__name__}: {e}")
