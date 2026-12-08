"""Konfigurasi global (.env) dan konfigurasi per karyawan AI (agents/<nama>/config.yaml)."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path | str | None = None) -> None:
    p = Path(path) if path else ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _expand(v):
    """Ganti ${VAR} atau ${VAR:-default} dengan environment variable."""
    if isinstance(v, str):
        return re.sub(
            r"\$\{(\w+)(?::-([^}]*))?\}",
            lambda m: os.environ.get(m.group(1)) or (m.group(2) or ""),
            v,
        )
    if isinstance(v, list):
        return [_expand(x) for x in v]
    if isinstance(v, dict):
        return {k: _expand(x) for k, x in v.items()}
    return v


def _int_list(v) -> list[int]:
    if v is None or v == "":
        return []
    if isinstance(v, int):
        return [v]
    if isinstance(v, str):
        v = [x for x in re.split(r"[,\s]+", v) if x]
    out = []
    for x in v:
        try:
            out.append(int(x))
        except (TypeError, ValueError):
            pass
    return out


@dataclass
class Settings:
    base_url: str = "http://localhost:20128/v1"
    api_key: str = ""
    default_model: str = "karyawan-ai"
    db_path: Path = ROOT / "data" / "karyawan.db"
    agents_dir: Path = ROOT / "agents"
    timezone: str = "Asia/Jakarta"
    dashboard_host: str = "127.0.0.1"
    dashboard_port: int = 8800
    dashboard_password: str = ""
    dashboard_secret: str = ""
    cookie_secure: bool = False
    office_view_token: str = ""   # kosong = link tim lihat-saja nonaktif
    artifact_dir: Path = ROOT / "Artifact"
    vault_dir: Path | None = None  # kosong = <folder induk agents>/vault
    rapat_pagi: str = ""   # cron subuh (WIB). Kosongkan untuk mematikan.
    rapat_malam: str = ""
    rapat_laporan: str = "data"      # data (0 token per agen) | llm (tiap agen aktif merangkai 3 baris)
    rapat_tampil_detik: int = 120    # lama animasi rapat di kantor 3D
    watchdog_menit: int = 15         # agen dianggap macet bila status kerja tidak berubah selama ini
    briefing_chars: int = 3500
    internal_token: str = ""         # untuk cron sistem: POST /internal/rapat/<pagi|malam>
    telegram_owner_id: int | None = None  # Chat ID khusus Owner/Pemilik utama (untuk notifikasi rapat)
    gdrive_artifact_dir: Path | None = None  # Folder sinkronisasi Google Drive (misal I:/My Drive/AI Office/Artifact)
    gdrive_folder_id: str = "1PHTy02Wc6cJnwbpLLN0wB6F7dH1xF52J"
    wa_bridge_port: int = 3002
    wa_agent: str = "lin"
    wa_bridge_autostart: bool = True

    def vault_path(self) -> Path:
        return Path(self.vault_dir) if self.vault_dir else Path(self.agents_dir).parent / "vault"

    def daily_artifact_path(self) -> Path:
        return get_daily_artifact_dir(self.artifact_dir.parent, self.timezone)

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        e = os.environ.get
        return cls(
            base_url="" if (e("NINEROUTER_BASE_URL") or "").lower() == "off" else (e("NINEROUTER_BASE_URL") or cls.base_url).rstrip("/"),
            api_key=e("NINEROUTER_API_KEY", ""),
            default_model=e("DEFAULT_MODEL") or cls.default_model,
            db_path=Path(e("DB_PATH") or ROOT / "data" / "karyawan.db"),
            agents_dir=Path(e("AGENTS_DIR") or ROOT / "agents"),
            timezone=e("TIMEZONE") or cls.timezone,
            dashboard_host=e("DASHBOARD_HOST") or ("0.0.0.0" if e("PORT") else cls.dashboard_host),
            dashboard_port=int(e("DASHBOARD_PORT") or e("PORT") or cls.dashboard_port),
            dashboard_password=e("DASHBOARD_PASSWORD", ""),
            dashboard_secret=e("DASHBOARD_SECRET", ""),
            cookie_secure=e("DASHBOARD_COOKIE_SECURE", "0") == "1",
            office_view_token=e("OFFICE_VIEW_TOKEN", ""),
            artifact_dir=Path(e("ARTIFACT_DIR") or ROOT / "Artifact"),
            vault_dir=Path(e("VAULT_DIR")) if e("VAULT_DIR") else None,
            rapat_pagi=e("RAPAT_PAGI", cls.rapat_pagi),
            rapat_malam=e("RAPAT_MALAM", cls.rapat_malam),
            rapat_laporan=(e("RAPAT_LAPORAN") or cls.rapat_laporan).lower(),
            rapat_tampil_detik=int(e("RAPAT_TAMPIL_DETIK") or cls.rapat_tampil_detik),
            watchdog_menit=int(e("WATCHDOG_MENIT") or cls.watchdog_menit),
            briefing_chars=int(e("BRIEFING_CHARS") or cls.briefing_chars),
            internal_token=e("INTERNAL_TOKEN", ""),
            telegram_owner_id=int(e("TELEGRAM_OWNER_ID")) if (e("TELEGRAM_OWNER_ID") or "").strip().lstrip("-").isdigit() else None,
            gdrive_artifact_dir=Path(e("GDRIVE_ARTIFACT_PATH")) if e("GDRIVE_ARTIFACT_PATH") else (
                Path("I:/My Drive/AI Office/Artifact") if Path("I:/My Drive/AI Office/Artifact").exists() else None
            ),
            gdrive_folder_id=e("GDRIVE_FOLDER_ID") or "1PHTy02Wc6cJnwbpLLN0wB6F7dH1xF52J",
            wa_bridge_port=int(e("WA_BRIDGE_PORT") or 3002),
            wa_agent=e("WA_AGENT") or "lin",
            wa_bridge_autostart=e("WA_BRIDGE_AUTOSTART", "1") == "1",
        )


def get_daily_artifact_dir(root: Path = ROOT, tz_str: str = "Asia/Jakarta") -> Path:
    """Mengembalikan folder Artifact/<YYYY-MM-DD> hari ini.
    Otomatis memeriksa dan membuat folder tanggal jika belum ada, serta membuat file penanda (marking).
    """
    try:
        from zoneinfo import ZoneInfo
        from datetime import datetime
        now_dt = datetime.now(ZoneInfo(tz_str))
    except Exception:
        from datetime import datetime
        now_dt = datetime.now()

    date_str = now_dt.strftime("%Y-%m-%d")
    daily_dir = (root / "Artifact" / date_str).resolve()
    daily_dir.mkdir(parents=True, exist_ok=True)

    # Buat file marking/penanda tanggal jika belum ada
    marking_file = daily_dir / ".marking"
    if not marking_file.exists():
        marking_file.write_text(
            f"Artifact Date: {date_str}\nCreated: {now_dt.isoformat()}\nMarking: Contains all AI Office outputs and deliverables for {date_str}\n",
            encoding="utf-8"
        )

    readme_file = daily_dir / "README.md"
    if not readme_file.exists():
        readme_file.write_text(
            f"# AI Office Artifacts — {date_str}\n\n"
            f"Folder ini berisi seluruh output, deliverable, draf, dan berkas yang diproduksi oleh AI Office pada tanggal **{date_str}**.\n",
            encoding="utf-8"
        )

    return daily_dir


@dataclass
class AgentConfig:
    name: str
    dir: Path
    title: str = ""
    model: str = ""
    max_steps: int = 8
    history_messages: int = 40
    tools: list[str] = field(default_factory=list)
    approval_required: list[str] = field(default_factory=list)
    telegram_token: str = ""
    allowed_chat_ids: list[int] = field(default_factory=list)
    schedules: list[dict] = field(default_factory=list)
    can_delegate_to: list[str] = field(default_factory=list)
    office_color: str = ""
    division: str = ""          # komando | strategi | data | infra | funnel | distribusi
    role: str = "sub"           # orchestrator | head | sub
    alias: str = ""             # nama tampilan, mis. S.E.M.A.R.


def load_agents(settings: Settings) -> list[AgentConfig]:
    out: list[AgentConfig] = []
    if not settings.agents_dir.exists():
        return out
    for d in sorted(settings.agents_dir.iterdir()):
        cfg_path = d / "config.yaml"
        if not d.is_dir() or d.name.startswith("_") or not cfg_path.exists():
            continue
        raw = _expand(yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {})
        tg = raw.get("telegram") or {}
        out.append(
            AgentConfig(
                name=raw.get("name") or d.name,
                dir=d,
                title=raw.get("title", d.name),
                model=raw.get("model") or settings.default_model,
                max_steps=int(raw.get("max_steps", 8)),
                history_messages=int(raw.get("history_messages", 40)),
                tools=list(raw.get("tools") or []),
                approval_required=list(raw.get("approval_required") or []),
                telegram_token=tg.get("token", "") or "",
                allowed_chat_ids=_int_list(tg.get("allowed_chat_ids")),
                schedules=list(raw.get("schedules") or []),
                can_delegate_to=list(raw.get("can_delegate_to") or []),
                office_color=str((raw.get("office") or {}).get("color", "")),
                division=str(raw.get("division", "")),
                role=str(raw.get("role", "sub")),
                alias=str(raw.get("alias") or (raw.get("title", d.name)).split(" — ")[0]),
            )
        )
    return out
