# Lapisan model: 9Router atau langsung ke Claude / Gemini / GPT

Setiap agen memakai `model:` di `config.yaml` (bawaan dari `MODEL_ORCH`, `MODEL_HEAD`, `MODEL_SUB` di `.env`).

| Tulisan | Arti |
|---|---|
| `karyawan-ai` | penyedia bawaan (9Router bila aktif, atau `LLM_DEFAULT_PROVIDER`) |
| `anthropic:<model>` atau `claude:<model>` | langsung ke API Anthropic (adaptor Messages API native, tool calling penuh) |
| `gemini:<model>` | langsung ke Gemini (endpoint kompatibel OpenAI milik Google) |
| `openai:<model>` atau `gpt:<model>` | langsung ke OpenAI |
| `anthropic:A, gemini:B, 9router:C` | **rantai cadangan**: dicoba berurutan bila yang depan gagal/kena limit |

Kunci: `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY` (isi yang dipakai saja). Tanpa 9Router: `NINEROUTER_BASE_URL=off`.
Nama model mengikuti dokumentasi penyedia saat Anda memasang (nama berubah dari waktu ke waktu).

Saran pembagian biaya: orkestrator & kepala divisi memakai model terkuat (keputusan, tinjauan), sub-agen memakai
model hemat. Rapat dengan `RAPAT_LAPORAN=data` hanya memakai 1 panggilan model (ringkasan manajer) per rapat.

Token tercatat per agen/penyedia di tabel `llm_usage` dan tampil di Kantor Virtual (Token keluar/diproses).

**Status uji:** adaptor diuji dengan server tiruan berformat sama (tes otomatis). Belum diuji ke API sungguhan
dari lingkungan pembuatan. Setelah mengisi kunci, jalankan `python run.py check`.
