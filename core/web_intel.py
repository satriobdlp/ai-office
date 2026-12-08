"""Modul Intelijen Web, YouTube, dan Media Sosial untuk AI Office.

Menyediakan pencarian web (DuckDuckGo), penonton dan pembaca transkrip YouTube,
serta ekstraktor konteks postingan media sosial (Instagram, Facebook, TikTok, Twitter/X).
"""
from __future__ import annotations

import html
import json
import re
import urllib.parse
import urllib.request
from typing import Any, List, Optional

import httpx
from ddgs import DDGS
from youtube_transcript_api import YouTubeTranscriptApi


def search_web(query: str, max_results: int = 5) -> str:
    """Mencari informasi di internet menggunakan DuckDuckGo."""
    query = (query or "").strip()
    if not query:
        return "Kueri pencarian tidak boleh kosong."

    try:
        ddgs = DDGS()
        results = list(ddgs.text(query, max_results=max(1, min(max_results, 10))))
    except Exception as e:
        return f"Pencarian web gagal: {e}"

    if not results:
        return f"Tidak ada hasil pencarian ditemukan untuk: '{query}'."

    rows = [f"[HASIL PENCARIAN WEB: '{query}']"]
    for idx, r in enumerate(results, start=1):
        title = r.get("title", "(Tanpa judul)").strip()
        link = r.get("href", "").strip()
        snippet = r.get("body", "").strip()
        rows.append(f"{idx}. {title}\n   URL: {link}\n   Ringkasan: {snippet}")

    rows.append("\nTip: Gunakan http_get(url) untuk membaca artikel lengkap dari URL di atas.")
    return "\n\n".join(rows)


def extract_youtube_id(url: str) -> Optional[str]:
    """Mengekstrak ID video YouTube dari berbagai format URL (watch, shorts, youtu.be, embed)."""
    clean = url.strip()
    patterns = [
        r"(?:v=|\/v\/|youtu\.be\/|\/embed\/|\/shorts\/)([a-zA-Z0-9_-]{11})",
        r"^([a-zA-Z0-9_-]{11})$"
    ]
    for p in patterns:
        m = re.search(p, clean)
        if m:
            return m.group(1)
    return None


def get_youtube_context(url_or_id: str) -> str:
    """Mengekstrak info video YouTube dan transkrip dialog lengkap dengan penanda waktu."""
    vid = extract_youtube_id(url_or_id)
    if not vid:
        return f"URL YouTube tidak valid: {url_or_id}. Pastikan formatnya youtube.com/watch?v=... atau youtu.be/..."

    video_url = f"https://www.youtube.com/watch?v={vid}"

    # 1. Ambil metadata video via YouTube oEmbed API
    title = f"YouTube Video ({vid})"
    author = "Tidak diketahui"
    try:
        oembed_url = f"https://www.youtube.com/oembed?url={video_url}&format=json"
        req = urllib.request.Request(oembed_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            title = data.get("title", title)
            author = data.get("author_name", author)
    except Exception:
        pass

    # 2. Ambil transkrip dialog dengan timestamps
    transcript_text = ""
    lang_used = ""
    ytt = YouTubeTranscriptApi()

    try:
        tl = ytt.list(vid)
        # Prioritaskan bahasa Indonesia atau Inggris
        target_trans = None
        try:
            target_trans = tl.find_transcript(["id", "en"])
        except Exception:
            for t in tl:
                target_trans = t
                break

        if target_trans:
            snippets = target_trans.fetch()
            lang_used = getattr(target_trans, "language", getattr(target_trans, "language_code", "unknown"))
        else:
            snippets = ytt.fetch(vid)
            lang_used = "default"

        lines = []
        for s in snippets:
            seconds = int(s.start)
            m, sec = divmod(seconds, 60)
            h, m = divmod(m, 60)
            time_str = f"{h:02d}:{m:02d}:{sec:02d}" if h > 0 else f"{m:02d}:{sec:02d}"
            txt = (s.text or "").strip()
            if txt:
                lines.append(f"[{time_str}] {txt}")

        transcript_text = "\n".join(lines)
    except Exception as e:
        err_msg = str(e)
        if "Subtitles are disabled" in err_msg or "NoTranscriptFound" in err_msg or "TranscriptsDisabled" in err_msg:
            transcript_text = "(Transkrip/takarir dinonaktifkan oleh pembuat video atau belum tersedia secara otomatis)"
        else:
            transcript_text = f"(Gagal mengambil transkrip: {err_msg[:120]})"

    out = (
        f"[TRANSKRIP VIDEO YOUTUBE]\n"
        f"Judul: {title}\n"
        f"Channel/Kreator: {author}\n"
        f"URL: {video_url}\n"
        f"Bahasa: {lang_used or 'N/A'}\n"
        f"----------------------------------------\n"
        f"{transcript_text[:250_000]}"
    )
    return out


def get_social_post_context(url: str) -> str:
    """Mengekstrak teks postingan, caption, judul, dan metadata dari Instagram, Facebook, TikTok, atau Twitter."""
    url = url.strip()
    u = urllib.parse.urlparse(url)
    netloc = u.netloc.lower()

    platform = "Media Sosial"
    if "instagram.com" in netloc:
        platform = "Instagram"
    elif "facebook.com" in netloc or "fb.watch" in netloc:
        platform = "Facebook"
    elif "tiktok.com" in netloc:
        platform = "TikTok"
    elif "twitter.com" in netloc or "x.com" in netloc:
        platform = "Twitter / X"

    headers = {
        "User-Agent": "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
        "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    try:
        with httpx.Client(timeout=12, follow_redirects=True, headers=headers) as client:
            resp = client.get(url)
            html_content = resp.text
    except Exception as e:
        return f"Gagal mengakses tautan {platform}: {e}"

    # Ekstraksi OpenGraph metadata
    def find_meta(prop_name: str) -> str:
        pattern = rf'<meta\s+(?:property|name)=[\"\\\']{re.escape(prop_name)}[\"\\\']\s+content=[\"\\\'](.*?)[\"\\\']'
        m = re.search(pattern, html_content, re.IGNORECASE | re.DOTALL)
        if m:
            return html.unescape(m.group(1).strip())
        return ""

    og_title = find_meta("og:title")
    og_desc = find_meta("og:description")
    og_site = find_meta("og:site_name") or platform

    # Coba tag <title> jika og:title kosong
    if not og_title:
        title_m = re.search(r'<title>(.*?)</title>', html_content, re.IGNORECASE | re.DOTALL)
        if title_m:
            og_title = html.unescape(title_m.group(1).strip())

    # Bersihkan login wall redirects
    is_login_wall = "accounts/login" in html_content or "Log in to Facebook" in html_content or "login_form" in html_content

    if not og_desc and is_login_wall:
        return (
            f"[KONTEN {platform.upper()}]\n"
            f"URL: {url}\n"
            f"Status: Postingan/Akun berada di balik login wall atau akun privat.\n"
            f"Catatan: Meta (Instagram/Facebook) membatasi akses publik tanpa login untuk postingan ini. "
            f"Owner dapat menyalin teks caption secara langsung ke percakapan atau memberikan tangkapan layar (screenshot)."
        )

    out = [
        f"[KONTEN {platform.upper()}]",
        f"Platform: {og_site}",
        f"URL: {url}",
    ]
    if og_title:
        out.append(f"Judul / Akun: {og_title}")
    if og_desc:
        out.append(f"Caption / Konten:\n{og_desc}")
    else:
        out.append("Caption / Konten: (Teks caption tidak terdeteksi di metadata publik)")

    return "\n".join(out)
