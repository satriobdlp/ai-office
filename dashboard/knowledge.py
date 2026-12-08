"""Halaman Basis Memori & Pengetahuan (RAG) untuk AI Office.
Menyediakan antarmuka visual terpadu untuk:
1. Mengelola profil klien dan proyek (.md) di vault/Klien/
2. Mengelola pedoman konteks brand di vault/Konteks/
3. Menguji pencarian RAG (FTS5 + BM25) secara live
4. Meninjau & menyetujui draf SOP dari agen
"""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from core.vault import split_front

if TYPE_CHECKING:
    from core.runtime import Runtime


KNOWLEDGE_CSS = r"""
<style>
/* Header & Layout */
.kn-wrap { display: flex; flex-direction: column; gap: 20px; }
.kn-header { display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 14px; }
.kn-header h1 { margin: 0 0 6px 0; font-size: 24px; font-weight: 700; color: var(--fg); }
.kn-header p { margin: 0; color: var(--mut); font-size: 12px !important; max-width: 780px; line-height: 1.5; }

/* Stats Bar */
.kn-stats-bar { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 4px; }
.kn-stat-chip {
  background: var(--card); border: 1px solid var(--bd); border-radius: 8px; padding: 6px 12px;
  display: inline-flex; align-items: center; gap: 8px; font-size: 12.5px; font-weight: 500; color: var(--fg);
}
.kn-stat-dot { width: 8px; height: 8px; border-radius: 50%; }

/* Tabs */
.kn-tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--bd); padding-bottom: 0; margin-top: 10px; }
.kn-tab {
  background: none; border: none; padding: 10px 16px; font-size: 13.5px; font-weight: 600;
  color: var(--mut); cursor: pointer; border-bottom: 2px solid transparent; transition: all .15s;
  display: inline-flex; align-items: center; gap: 7px;
}
.kn-tab:hover { color: var(--fg); }
.kn-tab.active { color: var(--ac); border-bottom-color: var(--ac); }

/* Client Cards Grid */
.kn-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 16px; margin-top: 16px; }
.kn-card {
  background: var(--card); border: 1px solid var(--bd); border-radius: 12px; padding: 18px;
  display: flex; flex-direction: column; gap: 12px; transition: border-color .15s, box-shadow .15s;
  position: relative;
}
.kn-card:hover { border-color: var(--ac); box-shadow: 0 4px 14px rgba(0,0,0,0.06); }
.kn-card-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
.kn-card-title { margin: 0; font-size: 16px; font-weight: 700; color: var(--fg); line-height: 1.3; }
.kn-card-badge { font-size: 11px; padding: 2px 7px; border-radius: 4px; background: rgba(37,99,235,0.1); color: var(--ac); font-weight: 600; }
.kn-card-tags { display: flex; gap: 5px; flex-wrap: wrap; }
.kn-tag { font-size: 11px; padding: 1px 6px; border-radius: 4px; background: var(--stagebg); color: var(--mut); }
.kn-card-snip { font-size: 12.5px; color: var(--mut); line-height: 1.45; max-height: 72px; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; }
.kn-card-foot {
  display: flex; align-items: center; justify-content: space-between; padding-top: 10px;
  border-top: 1px solid var(--bd); font-size: 11.5px; color: var(--mut); margin-top: auto;
}
.kn-btn-sm {
  background: var(--stagebg); border: 1px solid var(--bd); border-radius: 6px; padding: 4px 10px;
  font-size: 12px; font-weight: 500; color: var(--fg); cursor: pointer; transition: all .15s;
  text-decoration: none; display: inline-flex; align-items: center; gap: 4px;
}
.kn-btn-sm:hover { background: var(--bd); color: var(--fg); text-decoration: none; }
.kn-btn-sm.primary { background: var(--ac); border-color: var(--ac); color: #fff; font-weight: 600; }
.kn-btn-sm.primary:hover { opacity: .9; }
.kn-btn-sm.danger { color: var(--bad); }
.kn-btn-sm.danger:hover { background: rgba(220,38,38,0.1); border-color: var(--bad); }

/* Buttons */
.kn-btn-act {
  background: var(--ac); color: #fff; border: 1px solid var(--ac); border-radius: 8px;
  padding: 8px 16px; font-size: 13px; font-weight: 600; cursor: pointer; transition: opacity .15s;
  display: inline-flex; align-items: center; gap: 6px; text-decoration: none;
}
.kn-btn-act:hover { opacity: .9; color: #fff; text-decoration: none; }

/* Live Search Box */
.kn-search-box {
  background: var(--card); border: 1px solid var(--bd); border-radius: 12px; padding: 20px;
  display: flex; flex-direction: column; gap: 14px; margin-top: 16px;
}
.kn-search-input-wrap { display: flex; gap: 10px; align-items: center; }
.kn-search-input {
  flex: 1; background: var(--stagebg); border: 1px solid var(--bd); border-radius: 8px;
  padding: 10px 14px; font-size: 14px; color: var(--fg); outline: none; font-family: inherit;
}
.kn-search-input:focus { border-color: var(--ac); }
.kn-result-card {
  background: var(--stagebg); border: 1px solid var(--bd); border-radius: 8px; padding: 12px 14px;
  display: flex; flex-direction: column; gap: 6px; border-left: 3px solid var(--ac);
}
.kn-result-head { display: flex; align-items: center; justify-content: space-between; font-size: 13px; font-weight: 600; }
.kn-result-snip { font-size: 12.5px; color: var(--fg); line-height: 1.5; }

/* Modal Editor */
.kn-modal-backdrop {
  position: fixed; inset: 0; background: rgba(0,0,0,0.65); z-index: 1000;
  display: none; align-items: center; justify-content: center; padding: 20px;
  backdrop-filter: blur(2px);
}
.kn-modal-box {
  background: var(--card); border: 1px solid var(--bd); border-radius: 14px;
  width: 100%; max-width: 820px; max-height: 90vh; display: flex; flex-direction: column;
  box-shadow: 0 20px 40px rgba(0,0,0,0.3); overflow: hidden;
}
.kn-modal-head {
  display: flex; align-items: center; justify-content: space-between; padding: 16px 20px;
  border-bottom: 1px solid var(--bd);
}
.kn-modal-head h3 { margin: 0; font-size: 17px; font-weight: 700; color: var(--fg); }
.kn-modal-body {
  padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px;
}
.kn-modal-foot {
  display: flex; justify-content: flex-end; gap: 10px; padding: 14px 20px;
  border-top: 1px solid var(--bd); background: var(--stagebg);
}
.kn-form-row { display: flex; flex-direction: column; gap: 6px; }
.kn-form-row label { font-size: 12px; font-weight: 600; color: var(--mut); text-transform: uppercase; letter-spacing: 0.5px; }
.kn-input {
  background: var(--stagebg); border: 1px solid var(--bd); border-radius: 6px; padding: 8px 12px;
  font-size: 13px; color: var(--fg); font-family: inherit; outline: none;
}
.kn-input:focus { border-color: var(--ac); }
.kn-editor-area {
  background: var(--stagebg); border: 1px solid var(--bd); border-radius: 8px; padding: 12px;
  font-size: 13px; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  color: var(--fg); line-height: 1.5; outline: none; resize: vertical; min-height: 280px;
}
.kn-preset-bar { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.kn-preset-btn {
  font-size: 11px; padding: 2px 8px; border-radius: 4px; background: var(--stagebg); border: 1px solid var(--bd);
  cursor: pointer; color: var(--mut); user-select: none; transition: all .1s;
}
.kn-preset-btn:hover { border-color: var(--ac); color: var(--ac); }

/* Floating Toast */
#kn-toast {
  position: fixed; bottom: 24px; right: 24px; z-index: 1100; background: #0f172a; color: #fff;
  border: 1px solid #334155; border-radius: 8px; padding: 10px 16px; font-size: 13px;
  box-shadow: 0 10px 20px rgba(0,0,0,0.3); display: none; align-items: center; gap: 8px;
}
</style>
"""

KNOWLEDGE_JS = r"""
<script>
"use strict";

function showKnToast(msg, isErr=false){
  const t = document.getElementById('kn-toast');
  if(!t) return;
  t.textContent = msg;
  t.style.display = 'flex';
  t.style.borderColor = isErr ? 'var(--bad)' : 'var(--ok)';
  clearTimeout(t._timer);
  t._timer = setTimeout(() => { t.style.display = 'none'; }, 3500);
}

function switchKnTab(tab){
  ['klien', 'konteks', 'rag', 'sop'].forEach(t => {
    const el = document.getElementById('kn-tab-' + t);
    const btn = document.getElementById('tab-btn-' + t);
    if(el) el.style.display = (t === tab ? 'block' : 'none');
    if(btn) btn.classList.toggle('active', t === tab);
  });
}

const TEMPLATES = {
  fnb: `## Ringkasan Brand\nDeskripsi singkat produk, signature dish, dan keunikan cita rasa.\n\n## Target Demografi & Persona Audiens\n- **Rentang Usia:** 18 – 30 tahun\n- **Karakteristik:** Gemar kuliner kekinian, aktif di media sosial (TikTok & IG Reels).\n- **Pain Points:** Mencari makanan enak dengan kemasan higienis & estetik.\n\n## Tone of Voice & Gaya Komunikasi\n- **Gaya:** Kasual, hangat, menggugah selera, santai.\n- **Panggilan Audiens:** Sobat Ngemil / Bestie Kuliner.\n- **Hook Angles Efektif:** POV review rasa, visual lelehan/tekstur, nostalgia masa kecil.\n\n## Nilai Jual Utama (USP)\n1. Resep otentik khas tanpa bahan pengawet sintetis\n2. Packaging estetik ramah gift/hampers\n3. Harga ramah kantong`,

  fashion: `## Ringkasan Brand\nDeskripsi brand fashion, konsep desain, dan target pasar.\n\n## Target Demografi & Persona Audiens\n- **Rentang Usia:** 20 – 35 tahun (Pria/Wanita)\n- **Karakteristik:** Sadar penampilan, menyukai OOTD & styling tips praktis.\n- **Pain Points:** Pakaian mudah kusut atau bahan gerah di iklim tropis.\n\n## Tone of Voice & Gaya Komunikasi\n- **Gaya:** Trendy, percaya diri, aspirasional, estetik.\n- **Hook Angles Efektif:** "3 Cara Styling...", "Outfit Anti Ribet untuk Ngantor", "Rekomendasi Warna Kulit...".\n\n## Nilai Jual Utama (USP)\n1. Bahan adem & breathable premium\n2. Desain timeless & versatile (formal & santai)\n3. Cutting pas sesuai postur Asia`,

  b2b: `## Ringkasan Layanan\nLayanan profesional yang disediakan dan solusi bisnis yang ditawarkan.\n\n## Target Demografi & Persona Audiens\n- **Target Jabatan:** Founder, Marketing Lead, Business Owner.\n- **Karakteristik:** Berorientasi pada efisiensi, ROI, dan pertumbuhan terukur.\n- **Pain Points:** Proses operasional manual yang memakan waktu dan biaya tinggi.\n\n## Tone of Voice & Gaya Komunikasi\n- **Gaya:** Profesional, kredibel, solutif, data-driven.\n- **Hook Angles Efektif:** Studi kasus nyata, framework efisiensi, bedah studi kompetitor.\n\n## Nilai Jual Utama (USP)\n1. Peningkatan efisiensi terukur dengan ROI jelas\n2. Tim spesialis berdedikasi tinggi`,

  konteks: `## Tujuan & Visi Brand\nPernyataan visi dan standar kualitas brand.\n\n## Aturan & Standar Komunikasi\n1. Setiap materi promosi wajib memuat Call-to-Action (CTA) yang jelas.\n2. Gunakan visual berkualitas tinggi tanpa watermark tidak sah.\n3. Selalu validasi data sebelum mempublikasikan angka statistik.\n\n## Batasan Penting (Don'ts)\n- Jangan pernah menjelekkan kompetitor secara langsung.\n- Hindari janji atau klaim berlebihan yang tidak dapat dipertanggungjawabkan.`
};

function applyTemplate(type){
  const t = TEMPLATES[type];
  if(!t) return;
  const cur = document.getElementById('ed-content').value.trim();
  if(cur && !confirm('Ganti isi dokumen dengan template pilihan?')) return;
  document.getElementById('ed-content').value = t;
}

function openNewModal(folder='klien'){
  document.getElementById('ed-title').textContent = (folder==='klien' ? '+ Tambah Profil Klien Baru' : '+ Tambah Dokumen Konteks');
  document.getElementById('ed-folder').value = folder;
  document.getElementById('ed-filename').value = (folder==='klien' ? 'Klien_Baru.md' : 'Pedoman_Baru.md');
  document.getElementById('ed-kategori').value = (folder==='klien' ? 'FnB & Kuliner' : 'Pedoman Brand');
  document.getElementById('ed-doctitle').value = '';
  document.getElementById('ed-tags').value = (folder==='klien' ? 'klien, fnb' : 'konteks, aturan');
  document.getElementById('ed-content').value = (folder==='klien' ? TEMPLATES.fnb : TEMPLATES.konteks);
  document.getElementById('ed-error').style.display = 'none';
  document.getElementById('modal-editor').style.display = 'flex';
}

function closeEditorModal(){
  document.getElementById('modal-editor').style.display = 'none';
}

async function editDoc(folder, filename){
  try {
    const res = await fetch('/api/knowledge/doc/' + encodeURIComponent(folder) + '/' + encodeURIComponent(filename));
    const data = await res.json();
    if(!res.ok) throw new Error(data.error || 'Gagal memuat dokumen');

    document.getElementById('ed-title').textContent = 'Edit Dokumen: ' + filename;
    document.getElementById('ed-folder').value = folder;
    document.getElementById('ed-filename').value = filename;
    document.getElementById('ed-kategori').value = data.kategori || '';
    document.getElementById('ed-doctitle').value = data.title || '';
    document.getElementById('ed-tags').value = (data.tags || []).join(', ');
    document.getElementById('ed-content').value = data.body || '';
    document.getElementById('ed-error').style.display = 'none';
    document.getElementById('modal-editor').style.display = 'flex';
  } catch(err){
    alert(err.message);
  }
}

async function saveDocument(){
  const folder = document.getElementById('ed-folder').value;
  const filename = document.getElementById('ed-filename').value.trim();
  const title = document.getElementById('ed-doctitle').value.trim() || filename.replace('.md','');
  const kategori = document.getElementById('ed-kategori').value.trim();
  const tags = document.getElementById('ed-tags').value.trim();
  const content = document.getElementById('ed-content').value.trim();
  const errEl = document.getElementById('ed-error');
  errEl.style.display = 'none';

  if(!filename || !content){
    errEl.textContent = 'Nama file dan isi dokumen wajib diisi.';
    errEl.style.display = 'block';
    return;
  }

  const btn = document.getElementById('btn-save-doc');
  btn.disabled = true;
  btn.textContent = 'Menyimpan...';

  try {
    const res = await fetch('/api/knowledge/save', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({folder, filename, title, kategori, tags, content})
    });
    const data = await res.json();
    if(res.ok && data.ok){
      showKnToast('✓ Dokumen berhasil disimpan dan diindeks ke RAG!');
      closeEditorModal();
      setTimeout(() => location.reload(), 800);
    } else {
      errEl.textContent = data.error || 'Gagal menyimpan dokumen.';
      errEl.style.display = 'block';
    }
  } catch(e){
    errEl.textContent = e.message;
    errEl.style.display = 'block';
  } finally {
    btn.disabled = false;
    btn.textContent = '💾 Simpan & Indeks ke RAG';
  }
}

async function deleteDoc(folder, filename){
  if(!confirm(`Hapus dokumen "${filename}" dari vault memori?`)) return;
  try {
    const res = await fetch('/api/knowledge/doc/' + encodeURIComponent(folder) + '/' + encodeURIComponent(filename), {method:'DELETE'});
    const data = await res.json();
    if(res.ok && data.ok){
      showKnToast('✓ Dokumen berhasil dihapus.');
      setTimeout(() => location.reload(), 800);
    } else {
      alert(data.error || 'Gagal menghapus');
    }
  } catch(e){
    alert(e.message);
  }
}

async function runRagSearch(){
  const q = document.getElementById('rag-query').value.trim();
  const resContainer = document.getElementById('rag-results');
  if(!q){
    resContainer.innerHTML = '<div class="mut" style="font-size:13px;padding:12px;text-align:center;">Ketik kata kunci untuk menguji pencarian.</div>';
    return;
  }

  resContainer.innerHTML = '<div class="mut" style="font-size:13px;padding:12px;text-align:center;">Mencari di indeks FTS5...</div>';

  try {
    const res = await fetch('/api/knowledge/search?q=' + encodeURIComponent(q));
    const data = await res.json();
    if(res.ok && data.hits && data.hits.length){
      resContainer.innerHTML = data.hits.map(h => `
        <div class="kn-result-card">
          <div class="kn-result-head">
            <span>📄 ${h.title || h.path} <small class="mut">(${h.path})</small></span>
            <span class="badge" style="font-size:11px;">Skor: ${h.score.toFixed(2)}</span>
          </div>
          <div class="kn-result-snip">${h.snippet}</div>
        </div>
      `).join('');
    } else {
      resContainer.innerHTML = '<div class="mut" style="font-size:13px;padding:12px;text-align:center;">Tidak ada catatan yang cocok dengan kueri tersebut.</div>';
    }
  } catch(e){
    resContainer.innerHTML = `<div style="color:var(--bad);padding:12px;text-align:center;">Error: ${e.message}</div>`;
  }
}

async function sk(w,n,a){
  const r = await fetch('/api/skills/' + encodeURIComponent(w) + '/' + encodeURIComponent(n) + '/' + a, {method:'POST'});
  const j = await r.json();
  alert(j.message || j.error);
  location.reload();
}
</script>
"""


def render_knowledge_page(rt: Runtime, active_tab: str = "klien") -> str:
    """Renders the comprehensive Memory & Knowledge Base (RAG) Hub."""
    v = rt.vault
    v.refresh()

    klien_dir = v.root / "Klien"
    klien_dir.mkdir(parents=True, exist_ok=True)
    klien_files = sorted(klien_dir.glob("*.md"))

    konteks_dir = v.root / "Konteks"
    konteks_dir.mkdir(parents=True, exist_ok=True)
    konteks_files = sorted(konteks_dir.glob("*.md"))

    # Extract client dossiers
    client_cards_html = []
    for p in klien_files:
        try:
            raw_text = p.read_text(encoding="utf-8", errors="replace")
            meta, body_doc = split_front(raw_text)
            title = meta.get("title") or p.stem.replace("_", " ")
            kategori = meta.get("kategori") or "Klien Aktif"
            tags = meta.get("tags") or []
            if isinstance(tags, str):
                tags = [t.strip() for t in tags.split(",") if t.strip()]
            tag_pills = "".join(f'<span class="kn-tag">#{html.escape(t)}</span>' for t in tags[:4])
            mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%d/%m/%Y %H:%M")

            # Clean preview
            snip_lines = [l.strip() for l in body_doc.splitlines() if l.strip() and not l.startswith("#")][:3]
            snip_text = " · ".join(snip_lines)[:180] or "Belum ada ringkasan detail."

            client_cards_html.append(f"""
            <div class="kn-card" id="card-{p.stem}">
              <div class="kn-card-head">
                <div>
                  <h3 class="kn-card-title">{html.escape(title)}</h3>
                  <div style="margin-top:4px;">{tag_pills}</div>
                </div>
                <span class="kn-card-badge">{html.escape(kategori)}</span>
              </div>
              <div class="kn-card-snip">{html.escape(snip_text)}</div>
              <div class="kn-card-foot">
                <span>Update: {mtime}</span>
                <div style="display:flex;gap:6px;">
                  <button class="kn-btn-sm primary" onclick="editDoc('klien', '{html.escape(p.name)}')">Lihat &amp; Edit</button>
                  <button class="kn-btn-sm danger" onclick="deleteDoc('klien', '{html.escape(p.name)}')">Hapus</button>
                </div>
              </div>
            </div>
            """)
        except Exception:
            pass

    if not client_cards_html:
        client_cards_content = """
        <div class="card" style="padding:32px;text-align:center;grid-column: 1 / -1;">
          <h3 style="margin:0 0 8px 0;font-size:16px;">Belum Ada Profil Klien</h3>
          <p class="mut" style="margin:0 0 16px 0;font-size:13px;">Tambahkan profil klien pertama agar Ming & tim AI otomatis memahami target demografi dan gaya konten.</p>
          <button class="kn-btn-act" onclick="openNewModal('klien')">+ Tambah Profil Klien Baru</button>
        </div>
        """
    else:
        client_cards_content = "".join(client_cards_html)

    # Extract context files
    konteks_cards_html = []
    for p in konteks_files:
        try:
            raw_text = p.read_text(encoding="utf-8", errors="replace")
            meta, body_doc = split_front(raw_text)
            title = meta.get("title") or p.stem.replace("_", " ")
            tags = meta.get("tags") or []
            if isinstance(tags, str):
                tags = [t.strip() for t in tags.split(",") if t.strip()]
            tag_pills = "".join(f'<span class="kn-tag">#{html.escape(t)}</span>' for t in tags[:4])
            mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%d/%m/%Y %H:%M")

            snip_lines = [l.strip() for l in body_doc.splitlines() if l.strip() and not l.startswith("#")][:3]
            snip_text = " · ".join(snip_lines)[:180] or "Pedoman & aturan kerja."

            is_core = (p.name == "_Inti.md")
            badge = '<span class="kn-card-badge" style="background:rgba(34,197,94,0.12);color:#16a34a">Wajib Dibaca Agen</span>' if is_core else '<span class="kn-card-badge">Pedoman</span>'
            del_btn = "" if is_core else f'<button class="kn-btn-sm danger" onclick="deleteDoc(\'konteks\', \'{html.escape(p.name)}\')">Hapus</button>'

            konteks_cards_html.append(f"""
            <div class="kn-card" id="card-{p.stem}">
              <div class="kn-card-head">
                <div>
                  <h3 class="kn-card-title">{html.escape(title)}</h3>
                  <div style="margin-top:4px;">{tag_pills}</div>
                </div>
                {badge}
              </div>
              <div class="kn-card-snip">{html.escape(snip_text)}</div>
              <div class="kn-card-foot">
                <span>Update: {mtime}</span>
                <div style="display:flex;gap:6px;">
                  <button class="kn-btn-sm primary" onclick="editDoc('konteks', '{html.escape(p.name)}')">Lihat &amp; Edit</button>
                  {del_btn}
                </div>
              </div>
            </div>
            """)
        except Exception:
            pass

    konteks_cards_content = "".join(konteks_cards_html)

    # SOP Drafts & Decisions (Preserve existing functionality)
    drafts_html = []
    for p in sorted((v.root / "SOP" / "_draf").glob("*/*.md")):
        try:
            meta, body_doc = split_front(p.read_text(encoding="utf-8", errors="replace"))
            who, name = p.parent.name, p.stem
            drafts_html.append(
                f"<div class=card style='margin-bottom:12px;padding:14px;border:1px solid var(--bd)'>"
                f"<div style='display:flex;align-items:center;gap:8px;margin-bottom:6px;'><b>{html.escape(name)}</b> "
                f"<span class='badge' style='background:#f59e0b22;color:#d97706'>draf usulan · {html.escape(rt.alias(who))}</span></div>"
                f"<p class=mut style='margin:4px 0 8px 0;font-size:12.5px;'>{html.escape(str(meta.get('description', '')))}<br>"
                f"Alasan: {html.escape(str(meta.get('alasan', '-')))}</p>"
                f"<details style='margin-bottom:10px'><summary style='cursor:pointer;font-size:12px;color:var(--ac)'>Lihat Isi Draf</summary>"
                f"<pre style='white-space:pre-wrap;background:var(--stagebg);padding:10px;border-radius:6px;font-size:12px;max-height:220px;overflow-y:auto;border:1px solid var(--bd)'>{html.escape(body_doc[:6000])}</pre></details>"
                f"<p style='margin:0'><button class='kn-btn-sm primary' onclick=\"sk('{html.escape(who)}','{html.escape(name)}','approve')\">Setujui SOP</button> "
                f"<button class='kn-btn-sm danger' onclick=\"sk('{html.escape(who)}','{html.escape(name)}','reject')\">Tolak Draf</button></p></div>"
            )
        except Exception:
            pass

    def recent_list(folder: str, n: int = 8) -> str:
        rows = v.recent(folder, n)
        if not rows:
            return "<tr><td class=mut colspan=2>Belum ada catatan.</td></tr>"
        return "".join(f"<tr><td class=mut style='white-space:nowrap;width:120px;'>{datetime.fromtimestamp(p.stat().st_mtime).strftime('%d/%m %H:%M')}</td>"
                       f"<td><b>{html.escape(p.stem)}</b><span class=mut style='display:block;font-size:11.5px;'>{html.escape(v.rel(p))}</span></td></tr>" for p in rows)

    rt.library.reload()
    n_sop = sum(1 for s_ in rt.library.items if s_.source == "sop")

    body = f"""
    {KNOWLEDGE_CSS}
    <div class="kn-wrap">
      <!-- Header -->
      <div class="kn-header">
        <div>
          <h1>🧠 Basis Memori &amp; Pengetahuan (RAG)</h1>
          <p>
            Pusat memori bersama seluruh karyawan AI. Simpan profil klien, target audiens, dan pedoman brand dalam format Markdown (.md). 
            Setiap kali agen menerima tugas, sistem secara otomatis melakukan <b>pencarian RAG</b> dan menyuntikkan konteks yang relevan ke dalam prompt kerja mereka.
          </p>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="kn-btn-act" onclick="openNewModal('klien')">+ Tambah Profil Klien</button>
          <button class="kn-btn-sm" onclick="openNewModal('konteks')" style="padding:8px 14px;font-size:13px;">+ Konteks Brand</button>
        </div>
      </div>

      <!-- Stats Bar -->
      <div class="kn-stats-bar">
        <div class="kn-stat-chip">
          <span class="kn-stat-dot" style="background:#2563eb;"></span>
          <b>{len(klien_files)} Klien Aktif</b>
        </div>
        <div class="kn-stat-chip">
          <span class="kn-stat-dot" style="background:#10b981;"></span>
          <b>{len(konteks_files)} Dokumen Konteks</b>
        </div>
        <div class="kn-stat-chip">
          <span class="kn-stat-dot" style="background:#8b5cf6;"></span>
          <b>{n_sop} SOP Tim Aktif</b>
        </div>
        <div class="kn-stat-chip" style="margin-left:auto;">
          <span class="kn-stat-dot" style="background:#22c55e;"></span>
          <span class="mut">Mesin RAG:</span> <b>SQLite FTS5 + BM25 Aktif</b>
        </div>
      </div>

      <!-- Navigation Tabs -->
      <div class="kn-tabs">
        <button id="tab-btn-klien" class="kn-tab active" onclick="switchKnTab('klien')">📁 Profil Klien &amp; Proyek ({len(klien_files)})</button>
        <button id="tab-btn-konteks" class="kn-tab" onclick="switchKnTab('konteks')">🏢 Konteks Brand ({len(konteks_files)})</button>
        <button id="tab-btn-rag" class="kn-tab" onclick="switchKnTab('rag')">🧪 Uji Pencarian RAG</button>
        <button id="tab-btn-sop" class="kn-tab" onclick="switchKnTab('sop')">📜 SOP &amp; Keputusan Tim</button>
      </div>

      <!-- Tab 1: Klien Cards -->
      <div id="kn-tab-klien">
        <div class="kn-grid" id="grid-klien">
          {client_cards_content}
        </div>
      </div>

      <!-- Tab 2: Konteks Cards -->
      <div id="kn-tab-konteks" style="display:none;">
        <div class="kn-grid" id="grid-konteks">
          {konteks_cards_content}
        </div>
      </div>

      <!-- Tab 3: RAG Search Tester -->
      <div id="kn-tab-rag" style="display:none;">
        <div class="kn-search-box">
          <div>
            <h3 style="margin:0 0 4px 0;font-size:16px;">🧪 Sandbox Uji Pencarian RAG (Retrieval-Augmented Generation)</h3>
            <p class="mut" style="margin:0;font-size:12.5px;">Ketik kata kunci untuk melihat dokumen mana dan potongan teks apa yang otomatis akan disuntikkan ke prompt agen saat menjalankan tugas.</p>
          </div>
          <div class="kn-search-input-wrap">
            <input type="text" id="rag-query" class="kn-search-input" placeholder="misal: target demografi kue ibu, atau sambal pedas sate asin..." onkeydown="if(event.key==='Enter')runRagSearch()">
            <button class="kn-btn-act" onclick="runRagSearch()">Cari di Memori</button>
          </div>
          <div id="rag-results" style="display:flex;flex-direction:column;gap:10px;margin-top:6px;">
            <div class="mut" style="font-size:13px;padding:12px;text-align:center;">Ketik kata kunci di atas untuk menguji pencarian memori.</div>
          </div>
        </div>
      </div>

      <!-- Tab 4: SOP & Decisions -->
      <div id="kn-tab-sop" style="display:none;">
        <div style="display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:20px;align-items:start;">
          <div>
            <h2>Usulan SOP dari Agen (Menunggu Persetujuan)</h2>
            {"".join(drafts_html) if drafts_html else '<p class=mut>Tidak ada draf usulan saat ini.</p>'}
            <h2 style="margin-top:24px;">Keputusan Tim Terbaru</h2>
            <table class="st-table"><thead><tr><th>Waktu</th><th>Judul Keputusan</th></tr></thead><tbody>{recent_list('keputusan')}</tbody></table>
          </div>
          <div>
            <div class="card" style="padding:16px;">
              <h3 style="margin:0 0 8px 0;font-size:14px;">Tentang Vault SOP</h3>
              <p class="mut" style="font-size:12.5px;margin:0 0 10px 0;">SOP yang disetujui otomatis terindeks sebagai keterampilan (*skill*) yang dapat dipanggil seluruh agen saat bekerja.</p>
              <div style="font-size:12px;color:var(--mut);">Lokasi folder: <code>vault/SOP/</code></div>
            </div>
            <h3 style="margin-top:16px;font-size:14px;">Pelajaran Terbaru</h3>
            <table class="st-table"><thead><tr><th>Waktu</th><th>Pelajaran</th></tr></thead><tbody>{recent_list('pelajaran', 6)}</tbody></table>
          </div>
        </div>
      </div>
    </div>

    <!-- Modal In-Browser Markdown Editor -->
    <div id="modal-editor" class="kn-modal-backdrop" onclick="if(event.target===this)closeEditorModal()">
      <div class="kn-modal-box">
        <div class="kn-modal-head">
          <h3 id="ed-title">Edit Dokumen Memori</h3>
          <button class="cal-modal-close" onclick="closeEditorModal()">✕</button>
        </div>
        <div class="kn-modal-body">
          <div style="display:grid;grid-template-columns: 140px 1fr 1fr; gap:12px;">
            <div class="kn-form-row">
              <label>Folder</label>
              <select id="ed-folder" class="kn-input">
                <option value="klien">Klien/</option>
                <option value="konteks">Konteks/</option>
              </select>
            </div>
            <div class="kn-form-row">
              <label>Nama File (.md)</label>
              <input type="text" id="ed-filename" class="kn-input" placeholder="misal: Klien_Baru.md">
            </div>
            <div class="kn-form-row">
              <label>Kategori / Tipe</label>
              <input type="text" id="ed-kategori" class="kn-input" placeholder="misal: FnB &amp; Kuliner">
            </div>
          </div>

          <div style="display:grid;grid-template-columns: 1fr 1fr; gap:12px;">
            <div class="kn-form-row">
              <label>Judul Tampilan</label>
              <input type="text" id="ed-doctitle" class="kn-input" placeholder="misal: Kue Ibu">
            </div>
            <div class="kn-form-row">
              <label>Tags (pisahkan koma)</label>
              <input type="text" id="ed-tags" class="kn-input" placeholder="klien, kuliner, gen-z">
            </div>
          </div>

          <!-- Preset Templates Bar -->
          <div class="kn-preset-bar">
            <span class="mut" style="font-size:11px;font-weight:600;margin-right:2px;">TEMPLATE:</span>
            <span class="kn-preset-btn" onclick="applyTemplate('fnb')">📋 Klien FnB</span>
            <span class="kn-preset-btn" onclick="applyTemplate('fashion')">📋 Klien Fashion &amp; Retail</span>
            <span class="kn-preset-btn" onclick="applyTemplate('b2b')">📋 Klien Jasa &amp; B2B</span>
            <span class="kn-preset-btn" onclick="applyTemplate('konteks')">🏢 Pedoman Brand Umum</span>
          </div>

          <div class="kn-form-row">
            <label>Isi Dokumen Markdown (.md)</label>
            <textarea id="ed-content" class="kn-editor-area" placeholder="# Tulis profil klien atau pedoman di sini..."></textarea>
          </div>
          <div id="ed-error" style="color:var(--bad);font-size:12px;display:none;"></div>
        </div>
        <div class="kn-modal-foot">
          <button class="kn-btn-sm" onclick="closeEditorModal()">Batal</button>
          <button id="btn-save-doc" class="kn-btn-act" onclick="saveDocument()">💾 Simpan &amp; Indeks ke RAG</button>
        </div>
      </div>
    </div>

    <!-- Toast Notification -->
    <div id="kn-toast"></div>
    """

    return body + KNOWLEDGE_JS
