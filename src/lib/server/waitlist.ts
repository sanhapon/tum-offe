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
	const supabaseUrl = platformEnv?.SUPABASE_URL || processEnv?.SUPABASE_URL;
	const supabaseAnonKey = platformEnv?.SUPABASE_ANON_KEY || processEnv?.SUPABASE_ANON_KEY;

	if (!supabaseUrl || !supabaseAnonKey) {
		// Allow local preview without breaking the UX if Supabase env is not configured yet
		if (import.meta.env.DEV) {
			console.info('[waitlist:dev-mock]', payload);
			return {
				ok: true,
				status: 'demo_recorded',
				message: 'บันทึกทดสอบในโหมด Dev แล้ว (ตั้งค่า SUPABASE_URL + SUPABASE_ANON_KEY เพื่อบันทึกลงฐานข้อมูลจริง)'
			};
		}
		return {
			ok: false,
			code: 503,
			message: 'ระบบยังไม่เชื่อมต่อฐานข้อมูล กรุณาลองใหม่อีกครั้งภายหลัง'
		};
	}

	const endpoint = `${supabaseUrl.replace(/\/$/, '')}/rest/v1/waitlist`;

	const response = await fetch(endpoint, {
		method: 'POST',
		headers: {
			'Content-Type': 'application/json',
			apikey: supabaseAnonKey,
			Authorization: `Bearer ${supabaseAnonKey}`,
			Prefer: 'return=minimal'
		},
		body: JSON.stringify({
			email: payload.email,
			creator_type: payload.creatorType,
			preferred_plan: payload.preferredPlan,
			video_concept: payload.videoConcept?.trim().slice(0, 500) || null,
			utm_source: payload.utmSource?.slice(0, 120) || null,
			country: payload.country?.slice(0, 8) || null
		})
	});

	if (response.ok) {
		return {
			ok: true,
			status: 'created',
			message:
				'ได้รับข้อมูลเรียบร้อยแล้ว! เมื่อเจนวิดีโอเสร็จ เราจะส่งลิงก์ดาวน์โหลดไปให้ทางอีเมลครับ'
		};
	}

	// Duplicate email (PostgreSQL unique_violation 23505)
	if (response.status === 409) {
		return {
			ok: true,
			status: 'already_registered',
			message: 'อีเมลนี้จองสิทธิ์ Early Access ไว้เรียบร้อยแล้วครับ เจอกันวันเปิดรอบแรก!'
		};
	}

	const errText = await response.text().catch(() => '');
	if (errText.includes('23505')) {
		return {
			ok: true,
			status: 'already_registered',
			message: 'อีเมลนี้จองสิทธิ์ Early Access ไว้เรียบร้อยแล้วครับ เจอกันวันเปิดรอบแรก!'
		};
	}

	console.error('[waitlist:supabase-error]', response.status, errText);
	return {
		ok: false,
		code: 502,
		message: 'ไม่สามารถบันทึกข้อมูลได้ชั่วคราว กรุณาลองใหม่อีกครั้ง'
	};
}
