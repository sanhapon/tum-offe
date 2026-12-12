# Phase 2 Cloud Deploy Guide (`0 บาท/เดือน` Scale-to-Zero)

เชื่อมต่อครบทั้งลูป: **`p3go.com` → Google Sheets + Cloudflare Worker (`waitUntil`) → Modal.com (Render `toon3d`) → Cloudflare R2 (MP4 Storage) → Resend (ส่งลิงก์เข้าเมล)**

---

## 1. ตั้งค่า Cloudflare R2 (ฟรี 10 GB + ฟรี Egress 100%)
1. เข้า Cloudflare Dashboard → **R2 Object Storage** → กด **Create bucket** ชื่อ `p3go-renders`
2. เข้า Bucket `p3go-renders` → **Settings**:
   - **Public Access:** ผูก Custom Domain เช่น `cdn.p3go.com` (แนะนำ) หรือเปิด **Public Development URL** (`https://pub-xxx.r2.dev`)
   - **Object Lifecycle Rules → Add rule:** ตั้งลบไฟล์ใน prefix `renders/` อัตโนมัติหลัง **7 วัน** (จะได้ไม่เต็มโควต้า 10 GB ฟรี)
3. ไปที่หน้าหลัก R2 → **Manage R2 API Tokens → Create API Token**:
   - Permissions: **Object Read & Write** เฉพาะ bucket `p3go-renders`
   - จดค่า: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`

---

## 2. ตั้งค่า Resend.com (ฟรี 3,000 อีเมล/เดือน)
1. สมัครฟรีที่ https://resend.com → เมนู **Domains → Add Domain** ใส่ `p3go.com`
2. กดเชื่อม DNS อัตโนมัติกับ Cloudflare (หรือก็อป DNS records ไปวางใน Cloudflare DNS) → รอ Verify ~1 นาที
3. เมนู **API Keys → Create API Key** → จดค่า `RESEND_API_KEY`
4. ตั้งผู้ส่งเป็น `RESEND_FROM_EMAIL="P3GO <noreply@p3go.com>"`

---

## 3. Deploy Worker ขึ้น Modal.com (ฟรี $30/เดือน, Scale-to-Zero)
1. สมัครฟรีที่ https://modal.com แล้วล็อกอินจาก Terminal:
   ```bash
   cd pipeline
   .venv/bin/modal setup
   ```
2. สร้าง Secret ชื่อ **`p3go-secrets`** ใน Modal Dashboard (**Secrets → Create new secret → Custom**) ใส่คีย์ดังนี้:
   - `GEMINI_API_KEY` = คีย์ Gemini ของคุณ
   - `GROQ_API_KEY` = *(ไม่บังคับ — ตัวสำรอง)*
   - `R2_ACCOUNT_ID` = Account ID ของ Cloudflare
   - `R2_ACCESS_KEY_ID` = R2 Access Key
   - `R2_SECRET_ACCESS_KEY` = R2 Secret Key
   - `R2_BUCKET_NAME` = `p3go-renders`
   - `R2_PUBLIC_BASE_URL` = `https://cdn.p3go.com` (หรือ `https://pub-xxx.r2.dev`)
   - `RESEND_API_KEY` = คีย์ Resend (`re_...`)
   - `RESEND_FROM_EMAIL` = `P3GO <noreply@p3go.com>`
   - `MODAL_WEBHOOK_SECRET` = ตั้งรหัสลับยาวๆ ของคุณเอง
   - `MAX_DAILY_JOBS` = `30` *(Daily Kill-Switch กันบอท)*
   - *(ไม่บังคับ)* `TELEGRAM_BOT_TOKEN` และ `TELEGRAM_CHAT_ID` สำหรับแจ้งเตือนเมื่อมี error หรือชนโควต้ารายวัน
3. Deploy ขึ้น Cloud ด้วย 1 คำสั่ง:
   ```bash
   cd pipeline
   .venv/bin/modal deploy modal_app.py
   ```
   หลัง deploy เสร็จ Modal จะแสดง URL ของ `trigger_render` (เช่น `https://<user>--p3go-video-worker-trigger-render.modal.run`)

4. ทดสอบรันบน Cloud ตรงๆ 1 คลิป (เช็กว่าสร้าง MP4 → ขึ้น R2 → เข้าอีเมลจริง):
   ```bash
   cd pipeline
   .venv/bin/modal run modal_app.py --prompt "ตั้มลืมเซฟงานตอน 17:59" --email "sanhapon@gmail.com"
   ```

---

## 4. ผูก Webhook กลับเข้า `p3go.com` (Cloudflare Workers)
เข้าไปที่ **Cloudflare Dashboard → Workers & Pages → `tum-offe` → Settings → Variables and Secrets** เพิ่ม 2 Secrets:
- `MODAL_RENDER_WEBHOOK_URL` = URL ของ `trigger_render` จากข้อ 3
- `MODAL_WEBHOOK_SECRET` = รหัสลับที่ตั้งไว้ให้ตรงกับ Modal

กด **Deploy** — เสร็จสมบูรณ์! ทุกครั้งที่มีคนกรอกพล็อตบน `https://p3go.com` ระบบจะบันทึก Google Sheet + เจนวิดีโอบน Modal + อัปโหลด R2 + ส่งลิงก์ดาวน์โหลดเข้าอีเมลให้อัตโนมัติ 24 ชม. ใน ~30 วินาทีครับ!
