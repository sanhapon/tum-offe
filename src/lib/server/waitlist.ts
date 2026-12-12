import { env as cfEnv, waitUntil } from 'cloudflare:workers';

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
const TECHNICAL_ERROR_MESSAGE =
	'มีปัญหาทางเทคนิค ไม่สามารถดำเนินการต่อได้ กรุณาลองใหม่อีกครั้งภายหลัง';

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

async function triggerModalRender(
	payload: WaitlistPayload,
	modalUrl: string,
	modalSecret?: string
): Promise<void> {
	try {
		const headers: Record<string, string> = {
			'Content-Type': 'application/json'
		};
		if (modalSecret) {
			headers['X-P3GO-Secret'] = modalSecret;
		}
		const resp = await fetch(modalUrl, {
			method: 'POST',
			headers,
			body: JSON.stringify({
				email: payload.email,
				creator_type: payload.creatorType,
				video_concept: payload.videoConcept?.trim().slice(0, 500) || '',
				mode: 'toon3d'
			})
		});
		if (!resp.ok) {
			const txt = await resp.text().catch(() => '');
			console.error(
				JSON.stringify({
					event: 'modal_trigger_error',
					status: resp.status,
					bodyPreview: txt.slice(0, 300)
				})
			);
		}
	} catch (err) {
		console.error(
			JSON.stringify({
				event: 'modal_trigger_network_error',
				error: err instanceof Error ? err.message : String(err)
			})
		);
	}
}

export async function saveWaitlistEntry(payload: WaitlistPayload): Promise<WaitlistResult> {
	const processEnv = (globalThis as { process?: { env?: Record<string, string | undefined> } })
		.process?.env;
	const webhookUrl = cfEnv?.GOOGLE_SHEETS_WEBHOOK_URL || processEnv?.GOOGLE_SHEETS_WEBHOOK_URL;
	const webhookSecret =
		cfEnv?.GOOGLE_SHEETS_WEBHOOK_SECRET || processEnv?.GOOGLE_SHEETS_WEBHOOK_SECRET;

	if (!webhookUrl) {
		if (import.meta.env.DEV) {
			console.info(
				JSON.stringify({
					event: 'waitlist_dev_mock',
					creatorType: payload.creatorType,
					preferredPlan: payload.preferredPlan
				})
			);
			return {
				ok: true,
				status: 'demo_recorded',
				message:
					'ได้รับข้อมูลเรียบร้อยแล้ว! เมื่อเจนวิดีโอเสร็จ เราจะส่งลิงก์ดาวน์โหลดไปให้ทางอีเมลครับ'
			};
		}

		console.error(
			JSON.stringify({
				event: 'waitlist_error',
				reason: 'missing_webhook_url',
				hasCfEnv: Boolean(cfEnv),
				envKeys: cfEnv ? Object.keys(cfEnv) : [],
				country: payload.country || null
			})
		);
		return {
			ok: false,
			code: 503,
			message: TECHNICAL_ERROR_MESSAGE
		};
	}

	let response: Response;
	try {
		response = await fetch(webhookUrl, {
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
	} catch (err) {
		console.error(
			JSON.stringify({
				event: 'waitlist_error',
				reason: 'webhook_network_error',
				error: err instanceof Error ? err.message : String(err)
			})
		);
		return {
			ok: false,
			code: 502,
			message: TECHNICAL_ERROR_MESSAGE
		};
	}

	if (!response.ok) {
		const errText = await response.text().catch(() => '');
		console.error(
			JSON.stringify({
				event: 'waitlist_error',
				reason: 'webhook_http_error',
				status: response.status,
				bodyPreview: errText.slice(0, 300)
			})
		);
		return {
			ok: false,
			code: 502,
			message: TECHNICAL_ERROR_MESSAGE
		};
	}

	let data: { ok?: boolean; status?: string; error?: string } = {};
	try {
		data = (await response.json()) as { ok?: boolean; status?: string; error?: string };
	} catch {
		console.error(
			JSON.stringify({
				event: 'waitlist_error',
				reason: 'webhook_non_json_response',
				status: response.status
			})
		);
		return {
			ok: false,
			code: 502,
			message: TECHNICAL_ERROR_MESSAGE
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
		const modalUrl = cfEnv?.MODAL_RENDER_WEBHOOK_URL || processEnv?.MODAL_RENDER_WEBHOOK_URL;
		const modalSecret = cfEnv?.MODAL_WEBHOOK_SECRET || processEnv?.MODAL_WEBHOOK_SECRET;
		if (modalUrl) {
			const jobPromise = triggerModalRender(payload, modalUrl, modalSecret);
			if (typeof waitUntil === 'function') {
				waitUntil(jobPromise);
			} else {
				void jobPromise;
			}
		}

		return {
			ok: true,
			status: 'created',
			message:
				'ได้รับข้อมูลเรียบร้อยแล้ว! เมื่อเจนวิดีโอเสร็จ เราจะส่งลิงก์ดาวน์โหลดไปให้ทางอีเมลครับ'
		};
	}

	console.error(
		JSON.stringify({
			event: 'waitlist_error',
			reason: 'webhook_app_error',
			error: data.error || 'unknown'
		})
	);
	return {
		ok: false,
		code: 502,
		message: TECHNICAL_ERROR_MESSAGE
	};
}
