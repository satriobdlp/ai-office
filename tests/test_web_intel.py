"""Unit tests for Web Search, YouTube, and Social Media Intelligence tools."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import Settings
from core.runtime import Runtime
from core.web_intel import search_web, get_youtube_context, get_social_post_context, extract_youtube_id


def test_extract_youtube_id():
    assert extract_youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_youtube_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_youtube_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_youtube_id("dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    print("test_extract_youtube_id passed")


def test_web_search_direct():
    res = search_web("AI news", max_results=2)
    assert "[HASIL PENCARIAN WEB:" in res
    assert "http" in res
    print("test_web_search_direct passed")


def test_youtube_context_direct():
    res = get_youtube_context("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert "[TRANSKRIP VIDEO YOUTUBE]" in res
    assert "Rick Astley" in res
    assert "[" in res and "]" in res  # timestamps present
    print("test_youtube_context_direct passed")


def test_social_context_direct():
    res = get_social_post_context("https://www.instagram.com/instagram/")
    assert "[KONTEN INSTAGRAM]" in res
    assert "Instagram" in res
    print("test_social_context_direct passed")


def test_agent_tools_execution():
    st = Settings.from_env()
    rt = Runtime(st)
    ming = rt.agents["ming"]
    hao = rt.agents["hao"]

    # 1. Verify tools registered
    for tool_name in ["cari_web", "tonton_youtube", "baca_link_sosmed", "http_get"]:
        assert tool_name in ming.tools, f"{tool_name} missing from Ming"
        assert tool_name in hao.tools, f"{tool_name} missing from Hao"

    # 2. Test Ming executing cari_web
    res_web = ming.execute_tool("cari_web", {"kueri": "Python programming"})
    assert "[HASIL PENCARIAN WEB:" in res_web

    # 3. Test Ming executing tonton_youtube
    res_yt = ming.execute_tool("tonton_youtube", {"url": "https://youtu.be/dQw4w9WgXcQ"})
    assert "[TRANSKRIP VIDEO YOUTUBE]" in res_yt
    assert "Rick Astley" in res_yt

    # 4. Test Ming executing http_get with a YouTube URL (smart routing)
    res_routed = ming.execute_tool("http_get", {"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"})
    assert "[TRANSKRIP VIDEO YOUTUBE]" in res_routed

    print("test_agent_tools_execution passed")


if __name__ == "__main__":
    test_extract_youtube_id()
    test_web_search_direct()
    test_youtube_context_direct()
    test_social_context_direct()
    test_agent_tools_execution()
    print("ALL WEB & MEDIA INTEL TESTS PASSED SUCCESSFULLY!")
