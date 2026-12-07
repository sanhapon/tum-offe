# Project Memory & Blueprint: Thai Webtoon Video-Gen SaaS (Agentic AI System)
> **Updated:** 2026-12-07 | **Workspace:** `/Users/sanhapon/video-projects`
> ใช้ไฟล์นี้เป็นหน่วยความจำตั้งต้นเมื่อเปิด Trajectory ใหม่

---

## 1. Product Vision & Business Model
- **แนวคิดหลัก:** เว็บ SaaS สร้างวิดีโอการ์ตูนสั้น/เว็บตูนพากย์ไทยแนวตั้ง (9:16 TikTok/Reels/Shorts) แบบมีตัวละครประจำช่องหน้าไม่เพี้ยน สำหรับครีเอเตอร์และร้านค้าไทย
- **จุดขายที่ชนะเว็บฝรั่ง (AutoShorts / Crayo / CapCut):**
  1. **Master Character Lock** — ล็อกหน้าตัวละครไม่เพี้ยนทุกตอน
  2. **เสียงพากย์ไทยธรรมชาติ + SFX ตบมุกคมๆ** (ไม่จำเป็นต้องมี BGM)
  3. **พาดหัวและฟอนต์ไทยสวย ไม่สระลอย ไม่บังแถบแคปชัน TikTok** (ไม่มี Subtitle ด้านล่าง)
- **โมเดลธุรกิจ (Hybrid Freemium + Credits):**
  - **Free Mode (โหมดประหยัด — คลังภาพวาด Puppet / Sprite Library):**
    - ต้นทุน ~`1 บาท/คลิป` (ค่าภาพ = 0 บาท)
    - สามารถจำกัดความยาว (เช่น 15–20 วิ) + ไม่มีลายน้ำ + 720p/30fps + จำกัดโควต้า (แนะนำ Welcome Credits หรือจำกัดรายวันพร้อม Daily Global Cap + Google Login กันปั๊มเมล)
    - ถ้าผู้ใช้พิมพ์พล็อตที่ไม่มีฉากในคลัง -> ใช้ฉากใกล้เคียง/คอมิกกราฟิกแทน พร้อมปุ่ม Upsell ชวนอัปเกรดโหมด AI Pro
  - **Pro Mode (เติมเครดิต — AI Image Gen วาดฉากอิสระ):**
    - เจนภาพใหม่ตามพล็อตอิสระ + 1080p 60 FPS + ไม่มีลายน้ำ + บันทึก Master Character ถาวร + คิว VIP
    - **Delivery UX:** รันแบบ Background -> อัปโหลด MP4 ขึ้น Cloudflare R2 -> **ส่งลิงก์ดาวน์โหลดเข้า Email** (ห้ามแนบไฟล์ MP4 ตรงๆ ในเมลเพราะเกินลิมิต 25 MB และลง Spam)

---

## 2. Scale-to-Zero Server & Cost Stack (`0 บาท/เดือน` ตอนไม่มีคนใช้)
> **ห้ามเช่า AWS EC2 เปิดทิ้งไว้ 24 ชม.** ช่วงยังไม่มีผู้ใช้ — ใช้ Scale-to-Zero Stack แทน:

| ส่วนของระบบ | บริการที่เลือก | Free Tier / หมายเหตุ |
|---|---|---|
| **Frontend + API** | **Cloudflare Workers** (SvelteKit / Next.js) | Free 100k req/วัน + Static Assets ฟรีไม่จำกัด (ใช้เชิงพาณิชย์ได้) |
| **Auth + DB + Credit Ledger** | **Supabase** (Postgres + Google Login) | Free 500MB + 50k MAU |
| **Render Worker (Background)** | **Modal.com** *(แนะนำสำหรับ Python+FFmpeg)* หรือ **Google Cloud Run Jobs** | Modal ฟรี \$30/เดือน / Cloud Run Scale-to-Zero |
| **Storage (MP4 / Images)** | **Cloudflare R2** | ฟรี 10GB + **ฟรี Egress 100%** (ตั้งลบไฟล์ฟรีหลัง 7 วัน) |
| **Email Delivery** | **Resend.com** | ฟรี 3,000 อีเมล/เดือน (ส่งเป็น Download Link) |
| **Payment (ไทย)** | **Stripe Thailand** หรือ **Omise** | รองรับ **PromptPay QR** |
| **Monitoring & Alerts** | **Sentry** (Error) + **UptimeRobot** (Uptime) + **Langfuse** (Agent Trace) + **Telegram Webhook** (Stuck Job / Budget Kill-Switch) | Free Tier ทั้งหมด (`0 บาท/เดือน`) |

### สรุปต้นทุนโดยประมาณ
- **Fixed Cost ช่วงเริ่มต้น:** `0–30 บาท/เดือน` (เฉพาะค่าโดเมน `.com` ปีละ ~350 บาท)
- **Variable Cost ต่อคลิป 30 วิ:**
  - โหมด Puppet (คลังภาพวาด): **~1 บาท/คลิป**
  - โหมด AI Gen 8 ฉาก (ต่อ API ตรง): **~10–13 บาท/คลิป** (ลดเหลือ **~2.5–4 บาท/คลิป** ได้ด้วยเทคนิค **2×2 Comic Grid** เจน 4 ช่องใน 1 ภาพแล้วครอป!)
- **AI APIs ที่เลือกใช้:**
  - **Google Gemini API (1 Key ครบ 3 อย่าง):** `gemini-2.5-flash` (เขียนบท/แตกฉาก ~0.04 บ. + Vision QA) + `Gemini TTS` (`Puck`, `Achernar`, `Alnilam`, `Fenrir` ~0.5 บ.) + `Gemini Image / Nano Banana` (~1–1.4 บ./ภาพ)
  - **Fal.ai (เสริม):** `Seedream` / `FLUX Kontext` (~0.9–1.4 บ./ภาพ)
  - **SFX:** คลังไฟล์เสียงสำเร็จรูป 30–50 เสียงใน R2/Docker (`0 บาท`)
  - *หมายเหตุ:* DeepSeek / Z.ai ไม่ได้ช่วยประหยัดมีนัยสำคัญเพราะ Text LLM แค่ ~0.5% ของต้นทุน และไม่มี Thai TTS/Character-Lock Image ที่เทียบเท่า

---

## 3. Agentic AI System Architecture
> **บทเรียนจาก Manus Automation เดิม:** ห้ามปล่อย General Agent วนคิด/เขียนโค้ดซ้ำทุกคลิป (เปลืองเครดิต 5–20 เท่าและคุมคุณภาพไม่ได้) — **อะไรที่ทำซ้ำให้เป็นโค้ด Python+FFmpeg ตายตัว (`0 บาท`), ใช้ AI Agent เฉพาะจุดที่ต้องคิดและต้องตรวจภาพเท่านั้น!**

```
[User Prompt + User Style Memory]
        │
        ▼
(1) Story & Hook Director Agent (Gemini 2.5 Flash)
    -> แตก JSON 6-8 ฉาก: บทพากย์, พาดหัว, แท็ก SFX, ช่วงเวลาแสงแดด
        │
        ▼
(2) Casting & Style Manager (Tool Agent)
    -> ดึง Master Character ID + เลือก Style Ref ให้ตรงเวลา (กลางวัน/กลางคืน)
        │
        ▼
(3) Asset Producer (Parallel Fan-out)
    -> สร้างภาพ (Puppet หรือ AI API) + สร้างเสียง TTS แยกตัวละคร พร้อมกัน
        │
        ▼
(4) Vision QA Critic Agent (Multimodal Gemini 2.5 Flash) ◄──┐
    -> ตรวจภาพจริง: หน้าเพี้ยน? ท้องฟ้าผิดเวลา? ตัวอักษรมั่ว?   │
    -> [ไม่ผ่าน & retry < 2] สั่งแก้เฉพาะฉากที่พัง ──────────┘
        │ [ผ่าน]
        ▼
(5) Deterministic Render & Delivery Worker (Python + FFmpeg on Modal/Cloud Run)
    -> มิกซ์เสียง+SFX -> เรนเดอร์ 60 FPS -> อัปโหลด R2 -> ส่งเมล Resend
```

- **Framework:** **LangGraph (Python)** + **Langfuse** (Tracing & Cost per Job)
- **Guardrails:** Max Retry `<= 1–2` ต่อฉาก, Daily Free Cap (Budget Kill-Switch), Stuck Job Alert (`> 5 นาที` แจ้ง Telegram + คืนเครดิตอัตโนมัติ)
- **User Style Memory (Supabase):** จำความชอบผู้ใช้แต่ละคนอัตโนมัติ

---

## 4. ความชอบ & สเปกมาตรฐานของซีรีส์ "ตั้ม" (อ้างอิงสำหรับ Prototype)
- **ชื่อตัวละคร:** ใช้ **"ตั้ม"** เท่านั้น (**ห้าม**ใช้ "ไอ้ตั้ม")
- **Magnific Master Characters ถาวร:** (บันทึกไว้ใน `/Users/sanhapon/video-projects/tum2d_engine/characters/manifest.json`)
  - `@tum` — Library ID: `2546162` (`lJaBD3Ugv9` 4K Turnaround + `jUmeT3BLD0` 4K Expressions)
  - `@thungngoen` — Library ID: `2546163` (`fHcZNwkCDY` 4K Turnaround)
  - `@prae` (น้องแพร) — Library ID: `2560358` (สาวออฟฟิศวัย 24 น่ารักสุภาพ ผมประบ่ามัดครึ่งหัว แว่นกรอบทอง เสื้อเชิ้ตขาว คาร์ดิแกนชมพูพาสเทล)
- **เสียง:** `Puck` (`voiceId: 714`, `gemini_v2_5_pro`) สปีด **`1.14x`**, **ไม่มีเพลง Background (`BGM = ปิด`)**, มีเฉพาะ **SFX ตบมุกคมๆ**
- **ภาพ & UI:** 9:16 1080×1920 60 FPS, มีพาดหัวและป้ายบอกเวลาโซนบน, **ไม่มี Subtitle ด้านล่าง** (ไม่บังแถบแคปชัน TikTok)

---

## 5. Roadmap การเริ่มต้น (เลือกเริ่มได้ทันทีใน Trajectory ใหม่)
- **เฟส 0 (Validate ตลาด — 3–7 วัน, งบ 0–300 บาท):** ทำหน้า Waitlist 1 หน้า (Cloudflare Workers + Google Sheets) ยิง TikTok Ads เบาๆ 200–300 บาทเทสต์กลุ่มครีเอเตอร์ว่ามีคนลงเมลอยากใช้กี่คน
- **เฟส 1 (สร้างแกน Agentic Pipeline บนเครื่อง — 3–5 วัน):** เขียน Python + LangGraph + Gemini API + FFmpeg ให้รัน 1 คำสั่งจบ (เอาไว้ปั้นคลิปช่องตั้มเองได้เลยด้วย)
- **เฟส 2 (ย้ายขึ้น Cloud `0 บาท/เดือน` — 2–3 วัน):** ดีพลอย Worker ขึ้น Modal.com + Cloudflare R2 + Resend Email
- **เฟส 3 (หน้าเว็บ MVP + เครดิต + Monitoring — 5–7 วัน):** Next.js/SvelteKit + Supabase Auth/Credits + PromptPay + Sentry/Langfuse/Telegram Alert
