export const CREATOR_TYPES = ['comedy', 'review_shop', 'storytelling', 'education'] as const;
export type CreatorType = (typeof CREATOR_TYPES)[number];

export const PREFERRED_PLANS = ['free_first', 'pro_credits', 'agency'] as const;
export type PreferredPlan = (typeof PREFERRED_PLANS)[number];

export interface WaitlistPayload {
	email: string;
	creatorType: CreatorType;
	preferredPlan: PreferredPlan;
	videoConcept?: string | null;
	utmSource?: string | null;
	country?: string | null;
}

export type WaitlistResult =
	| { ok: true; status: 'created' | 'already_registered' | 'demo_recorded'; message: string }
	| { ok: false; code: number; message: string };

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export function normalizeEmail(raw: string): string {
	return raw.trim().toLowerCase();
}

export function isValidEmail(email: string): boolean {
	return email.length >= 5 && email.length <= 254 && EMAIL_RE.test(email);
}

export function parseCreatorType(raw: unknown): CreatorType {
	if (typeof raw === 'string' && (CREATOR_TYPES as readonly string[]).includes(raw)) {
		return raw as CreatorType;
	}
	return 'comedy';
}

export function parsePreferredPlan(raw: unknown): PreferredPlan {
	if (typeof raw === 'string' && (PREFERRED_PLANS as readonly string[]).includes(raw)) {
		return raw as PreferredPlan;
	}
	return 'free_first';
}

export async function saveWaitlistEntry(
	payload: WaitlistPayload,
	platformEnv?: App.Platform['env']
): Promise<WaitlistResult> {
	const processEnv = (globalThis as { process?: { env?: Record<string, string | undefined> } })
		.process?.env;
	const webhookUrl =
		platformEnv?.GOOGLE_SHEETS_WEBHOOK_URL || processEnv?.GOOGLE_SHEETS_WEBHOOK_URL;
	const webhookSecret =
		platformEnv?.GOOGLE_SHEETS_WEBHOOK_SECRET || processEnv?.GOOGLE_SHEETS_WEBHOOK_SECRET;

	if (!webhookUrl) {
		// Allow local preview without breaking the UX if Google Sheets Webhook is not configured yet
		if (import.meta.env.DEV) {
			console.info('[waitlist:dev-mock]', payload);
			return {
				ok: true,
				status: 'demo_recorded',
				message:
					'บันทึกทดสอบในโหมด Dev แล้ว (ตั้งค่า GOOGLE_SHEETS_WEBHOOK_URL เพื่อบันทึกลง Google Sheet จริง)'
			};
		}
		return {
			ok: false,
			code: 503,
			message: 'ระบบยังไม่เชื่อมต่อ Google Sheet กรุณาลองใหม่อีกครั้งภายหลัง'
		};
	}

	const response = await fetch(webhookUrl, {
		method: 'POST',
		redirect: 'follow',
		headers: {
			'Content-Type': 'text/plain;charset=utf-8'
		},
		body: JSON.stringify({
			secret: webhookSecret || undefined,
			email: payload.email,
			creator_type: payload.creatorType,
			preferred_plan: payload.preferredPlan,
			video_concept: payload.videoConcept?.trim().slice(0, 500) || '',
			utm_source: payload.utmSource?.slice(0, 120) || '',
			country: payload.country?.slice(0, 8) || ''
		})
	});

	if (!response.ok) {
		const errText = await response.text().catch(() => '');
		console.error('[waitlist:google-sheets-http-error]', response.status, errText);
		return {
			ok: false,
			code: 502,
			message: 'ไม่สามารถบันทึกข้อมูลได้ชั่วคราว กรุณาลองใหม่อีกครั้ง'
		};
	}

	let data: { ok?: boolean; status?: string; error?: string } = {};
	try {
		data = (await response.json()) as { ok?: boolean; status?: string; error?: string };
	} catch {
		// If Google Apps Script returns non-JSON (e.g. misconfigured permissions)
		console.error('[waitlist:google-sheets-non-json]');
		return {
			ok: false,
			code: 502,
			message: 'ไม่สามารถบันทึกข้อมูลได้ชั่วคราว กรุณาลองใหม่อีกครั้ง'
		};
	}

	if (data.ok && data.status === 'already_registered') {
		return {
			ok: true,
			status: 'already_registered',
			message: 'อีเมลนี้ลงทะเบียนไว้เรียบร้อยแล้วครับ เมื่อเจนวิดีโอเสร็จเราจะส่งลิงก์ไปให้ทางอีเมล'
		};
	}

	if (data.ok) {
		return {
			ok: true,
			status: 'created',
			message:
				'ได้รับข้อมูลเรียบร้อยแล้ว! เมื่อเจนวิดีโอเสร็จ เราจะส่งลิงก์ดาวน์โหลดไปให้ทางอีเมลครับ'
		};
	}

	console.error('[waitlist:google-sheets-app-error]', data.error);
	return {
		ok: false,
		code: 502,
		message: 'ไม่สามารถบันทึกข้อมูลได้ชั่วคราว กรุณาลองใหม่อีกครั้ง'
	};
}
