// ===== Endpoint Google Apps Script untuk plugin plugins/gas_sheets.py =====
// Cara pasang:
// 1. Buka spreadsheet Anda -> Ekstensi -> Apps Script, tempel kode ini.
// 2. Project Settings -> Script properties: tambah SHARED_SECRET = (string acak panjang, sama dengan GAS_SHARED_SECRET di .env).
// 3. Isi daftar ALLOWED_SHEETS di bawah (HANYA sheet ini yang bisa diakses AI).
// 4. Deploy -> New deployment -> Web app. Execute as: Me. Who has access: Anyone.
//    (Akses dilindungi SHARED_SECRET.) Salin URL /exec ke GAS_WEBAPP_URL di .env.

const ALLOWED_SHEETS = ['Rekap', 'Penjualan', 'Kas'];   // <- ubah sesuai kebutuhan
const MAX_READ_ROWS = 500;

function doPost(e) {
  try {
    const req = JSON.parse(e.postData.contents);
    const secret = PropertiesService.getScriptProperties().getProperty('SHARED_SECRET');
    if (!secret || req.secret !== secret) return out({ ok: false, error: 'unauthorized' });
    if (ALLOWED_SHEETS.indexOf(req.sheet) === -1) return out({ ok: false, error: 'sheet tidak diizinkan' });

    const sh = SpreadsheetApp.getActive().getSheetByName(req.sheet);
    if (!sh) return out({ ok: false, error: 'sheet tidak ditemukan' });

    if (req.action === 'read') {
      const range = req.range ? sh.getRange(req.range) : sh.getDataRange();
      const values = range.getDisplayValues().slice(0, MAX_READ_ROWS);
      return out({ ok: true, values: values });
    }
    if (req.action === 'append') {
      if (!Array.isArray(req.row) || req.row.length > 50) return out({ ok: false, error: 'row tidak valid' });
      // Cegah formula injection: awali nilai teks yang diawali = + - @ dengan apostrof
      const row = req.row.map(v => (typeof v === 'string' && /^[=+\-@]/.test(v)) ? "'" + v : v);
      sh.appendRow(row);
      return out({ ok: true, row: sh.getLastRow() });
    }
    return out({ ok: false, error: 'action tidak dikenal' });
  } catch (err) {
    return out({ ok: false, error: String(err) });
  }
}

function out(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
