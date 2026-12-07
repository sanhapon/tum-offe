import { json, redirect } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
import {
	isValidEmail,
	normalizeEmail,
	parseCreatorType,
	parsePreferredPlan,
	saveWaitlistEntry
} from '#lib/server/waitlist.ts';

export const POST: RequestHandler = async ({ request, platform }) => {
	const contentType = request.headers.get('content-type') || '';
	const wantsJson =
		contentType.includes('application/json') ||
		(request.headers.get('accept') || '').includes('application/json');

	let rawEmail = '';
	let rawCreatorType: unknown = 'comedy';
	let rawPreferredPlan: unknown = 'free_first';
	let rawVideoConcept: string | null = null;
	let rawUtmSource: string | null = null;
	let honeypot = '';

	try {
		if (contentType.includes('application/json')) {
			const body = (await request.json()) as Record<string, unknown>;
			rawEmail = typeof body.email === 'string' ? body.email : '';
			rawCreatorType = body.creatorType;
			rawPreferredPlan = body.preferredPlan;
			rawVideoConcept = typeof body.videoConcept === 'string' ? body.videoConcept : null;
			rawUtmSource = typeof body.utmSource === 'string' ? body.utmSource : null;
			honeypot = typeof body.website === 'string' ? body.website : '';
		} else {
			const form = await request.formData();
			rawEmail = String(form.get('email') ?? '');
			rawCreatorType = form.get('creatorType');
			rawPreferredPlan = form.get('preferredPlan');
			rawVideoConcept = form.get('videoConcept') ? String(form.get('videoConcept')) : null;
			rawUtmSource = form.get('utmSource') ? String(form.get('utmSource')) : null;
			honeypot = String(form.get('website') ?? '');
		}
	} catch {
		return json({ ok: false, message: 'รูปแบบข้อมูลไม่ถูกต้อง' }, { status: 400 });
	}

	// Silent success for bot submissions filling the hidden honeypot field
	if (honeypot.trim().length > 0) {
		if (wantsJson) {
			return json({ ok: true, status: 'created', message: 'จองสิทธิ์สำเร็จแล้ว!' });
		}
		redirect(303, '/?joined=1');
	}

	const email = normalizeEmail(rawEmail);
	if (!isValidEmail(email)) {
		const message = 'กรุณากรอกอีเมลให้ถูกต้อง เช่น you@example.com';
		if (wantsJson) {
			return json({ ok: false, message }, { status: 400 });
		}
		redirect(303, '/?error=invalid_email#waitlist');
	}

	const result = await saveWaitlistEntry(
		{
			email,
			creatorType: parseCreatorType(rawCreatorType),
			preferredPlan: parsePreferredPlan(rawPreferredPlan),
			videoConcept: rawVideoConcept,
			utmSource: rawUtmSource,
			country: platform?.cf?.country ? String(platform.cf.country) : null
		},
		platform?.env
	);

	if (!result.ok) {
		if (wantsJson) {
			return json({ ok: false, message: result.message }, { status: result.code });
		}
		redirect(303, '/?error=server#waitlist');
	}

	if (wantsJson) {
		return json(result, { status: result.status === 'created' ? 201 : 200 });
	}

	redirect(303, '/?joined=1#waitlist');
};
