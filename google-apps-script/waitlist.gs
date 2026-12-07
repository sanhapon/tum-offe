/**
 * Google Apps Script — Waitlist Webhook สำหรับ Google Sheets
 *
 * วิธีติดตั้ง (ใช้เวลา 1 นาที):
 * 1. สร้าง Google Sheet ใหม่ (ตั้งชื่ออะไรก็ได้ เช่น "ToonFlow Waitlist")
 * 2. ไปที่เมนู Extensions (ส่วนขยาย) -> Apps Script
 * 3. ลบโค้ดเดิมออก แล้ววางโค้ดไฟล์นี้ทั้งหมดลงไป -> กด Save
 * 4. (แนะนำ) ตั้งค่า Secret เพื่อกันคนอื่นยิงตรง:
 *    - ไปที่ Project Settings (รูปเฟือง) -> Script Properties -> Add property
 *    - Property: WEBHOOK_SECRET | Value: ตั้งรหัสลับยาวๆ ของคุณเอง
 * 5. กด Deploy -> New deployment -> เลือก Type: Web app
 *    - Execute as: Me
 *    - Who has access: Anyone
 *    - กด Deploy -> อนุญาตสิทธิ์ (Authorize) -> ก็อป Web app URL
 * 6. นำ Web app URL ไปใส่ใน Cloudflare Workers Secrets ชื่อ GOOGLE_SHEETS_WEBHOOK_URL
 *    (และใส่ GOOGLE_SHEETS_WEBHOOK_SECRET ให้ตรงกับข้อ 4 ถ้าตั้งไว้)
 */

const HEADERS = [
  'Timestamp (TH)',
  'Email',
  'Creator Type',
  'Preferred Plan',
  'Video Concept',
  'UTM Source',
  'Country',
  'Status'
];

function doPost(e) {
  try {
    const raw = e && e.postData && e.postData.contents ? e.postData.contents : '{}';
    const data = JSON.parse(raw);

    // Optional shared secret check
    const expectedSecret = PropertiesService.getScriptProperties().getProperty('WEBHOOK_SECRET');
    if (expectedSecret && data.secret !== expectedSecret) {
      return jsonResponse({ ok: false, error: 'unauthorized' });
    }

    const email = String(data.email || '').trim().toLowerCase();
    if (!email || email.indexOf('@') < 1) {
      return jsonResponse({ ok: false, error: 'invalid_email' });
    }

    const lock = LockService.getScriptLock();
    lock.waitLock(10000);

    try {
      const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheets()[0];

      // Auto-create header row if sheet is empty
      if (sheet.getLastRow() === 0) {
        sheet.appendRow(HEADERS);
        sheet.getRange(1, 1, 1, HEADERS.length).setFontWeight('bold');
        sheet.setFrozenRows(1);
      }

      // Check duplicate email in column B (col 2)
      const lastRow = sheet.getLastRow();
      if (lastRow > 1) {
        const existingEmails = sheet
          .getRange(2, 2, lastRow - 1, 1)
          .getValues()
          .map(function (row) {
            return String(row[0] || '').trim().toLowerCase();
          });

        if (existingEmails.indexOf(email) !== -1) {
          return jsonResponse({ ok: true, status: 'already_registered' });
        }
      }

      const nowTH = Utilities.formatDate(new Date(), 'Asia/Bangkok', 'yyyy-MM-dd HH:mm:ss');

      sheet.appendRow([
        nowTH,
        email,
        String(data.creator_type || 'comedy'),
        String(data.preferred_plan || 'free_first'),
        String(data.video_concept || ''),
        String(data.utm_source || ''),
        String(data.country || ''),
        'รอสร้างคลิป'
      ]);

      return jsonResponse({ ok: true, status: 'created' });
    } finally {
      lock.releaseLock();
    }
  } catch (err) {
    return jsonResponse({ ok: false, error: String(err) });
  }
}

function jsonResponse(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(
    ContentService.MimeType.JSON
  );
}
