<script lang="ts">
	import { onMount } from 'svelte';

	type Character = {
		id: string;
		handle: string;
		name: string;
		role: string;
		badge: string;
		image: string;
		quote: string;
		accent: string;
	};

	const characters: Character[] = [
		{
			id: 'tum',
			handle: '@tum',
			name: 'ตั้ม',
			role: 'พนักงานออฟฟิศสายปั่น',
			badge: 'Master Lock #2546162',
			image: '/images/characters/tum.webp',
			quote: '“เจ้านายทักตอน 5 โมง 59... ชีวิตออฟฟิศมันเศร้า แต่ยอดวิวต้องปัง!”',
			accent: 'from-sky-500/20 to-indigo-500/20 border-sky-400/30'
		},
		{
			id: 'prae',
			handle: '@prae',
			name: 'น้องแพร',
			role: 'สาวออฟฟิศสุดคิ้วท์',
			badge: 'Master Lock #2560358',
			image: '/images/characters/prae.webp',
			quote: '“พี่ตั้มคะ ไฟล์งานรอบนี้แก้เป็น Final_v9 แล้วนะคะ…”',
			accent: 'from-rose-500/20 to-pink-500/20 border-rose-400/30'
		},
		{
			id: 'thungngoen',
			handle: '@thungngoen',
			name: 'เจ้าถุงเงิน',
			role: 'แมวส้มสายมองแรง',
			badge: 'Master Lock #2546163',
			image: '/images/characters/thungngoen.webp',
			quote: '“มนุษย์จะทำงานอีกนานไหม ข้าวเปียกยังไม่เทเลยนะ”',
			accent: 'from-amber-500/20 to-orange-500/20 border-amber-400/30'
		}
	];

	const creatorOptions = [
		{ value: 'comedy', label: 'การ์ตูนตลก / ชีวิตออฟฟิศ' },
		{ value: 'review_shop', label: 'ขายของ / รีวิวสินค้า' },
		{ value: 'storytelling', label: 'เล่าเรื่อง / ดราม่า / ผี' },
		{ value: 'education', label: 'สาระความรู้ / การเงิน' }
	] as const;

	const planOptions = [
		{ value: 'free_first', label: 'โหมดฟรี (เปิดใช้งาน)', disabled: false },
		{ value: 'pro_credits', label: 'โหมด Pro (เร็วๆ นี้)', disabled: true },
		{ value: 'agency', label: 'หลายช่อง / ร้านค้า (เร็วๆ นี้)', disabled: true }
	] as const;

	const TIKTOK_DEMO_URL = 'https://www.tiktok.com/@tum.office/video/7716121930599845172';
	const TIKTOK_VIDEO_ID = '7716121930599845172';

	let activeCharacterIndex = $state(0);
	let activeCharacter = $derived(characters[activeCharacterIndex]);
	let showTikTokEmbed = $state(false);

	let email = $state('');
	let creatorType = $state<(typeof creatorOptions)[number]['value']>('comedy');
	let preferredPlan = $state<(typeof planOptions)[number]['value']>('free_first');
	let videoConcept = $state('');
	let utmSource = $state('');

	let submitting = $state(false);
	let submitStatus = $state<'idle' | 'success' | 'error'>('idle');
	let statusMessage = $state('');
	let liveAnnouncement = $state('');

	let emailInputEl = $state<HTMLInputElement | null>(null);
	let emailAriaInvalid = $state<'false' | 'true'>('false');
	let emailDescribedBy = $state('email-hint');

	onMount(() => {
		const params = new URLSearchParams(window.location.search);
		const src = params.get('utm_source') || params.get('ref') || '';
		if (src) utmSource = src;

		if (params.get('joined') === '1') {
			submitStatus = 'success';
			statusMessage =
				'ได้รับข้อมูลเรียบร้อยแล้ว! เมื่อเจนวิดีโอเสร็จ เราจะส่งลิงก์ดาวน์โหลดไปให้ทางอีเมลครับ';
		} else if (params.get('error') === 'invalid_email') {
			submitStatus = 'error';
			statusMessage = 'กรุณากรอกอีเมลให้ถูกต้อง เช่น you@example.com';
		}
	});

	function syncEmailAria(announce = false) {
		if (!emailInputEl) return;
		const supportsUserInvalid = typeof CSS !== 'undefined' && CSS.supports('selector(:user-invalid)');
		const isInvalid = supportsUserInvalid
			? emailInputEl.matches(':user-invalid')
			: !emailInputEl.validity.valid;

		if (!supportsUserInvalid) {
			emailInputEl.classList.toggle('user-invalid-fallback', isInvalid);
			emailInputEl.classList.toggle('user-valid-fallback', !isInvalid);
		}

		emailAriaInvalid = isInvalid ? 'true' : 'false';
		emailDescribedBy = isInvalid ? 'email-hint email-error' : 'email-hint';

		if (isInvalid && announce) {
			liveAnnouncement = 'อีเมล: กรุณากรอกอีเมลในรูปแบบ you@example.com';
		} else if (!isInvalid) {
			liveAnnouncement = '';
		}
	}

	async function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		if (!emailInputEl) return;

		if (!emailInputEl.checkValidity()) {
			syncEmailAria(false);
			emailInputEl.focus();
			return;
		}

		submitting = true;
		submitStatus = 'idle';
		statusMessage = '';

		try {
			const res = await fetch('/api/waitlist', {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json',
					Accept: 'application/json'
				},
				body: JSON.stringify({
					email,
					creatorType,
					preferredPlan,
					videoConcept: videoConcept.trim() || undefined,
					utmSource: utmSource || undefined
				})
			});

			const data = (await res.json()) as { ok: boolean; message?: string };
			if (data.ok) {
				submitStatus = 'success';
				statusMessage =
					data.message ||
					'ได้รับข้อมูลเรียบร้อยแล้ว! เมื่อเจนวิดีโอเสร็จ เราจะส่งลิงก์ดาวน์โหลดไปให้ทางอีเมลครับ';
				liveAnnouncement = statusMessage;
				email = '';
				videoConcept = '';
				emailAriaInvalid = 'false';
				emailDescribedBy = 'email-hint';
			} else {
				submitStatus = 'error';
				statusMessage = data.message || 'เกิดข้อผิดพลาด กรุณาลองใหม่อีกครั้ง';
				liveAnnouncement = statusMessage;
			}
		} catch {
			submitStatus = 'error';
			statusMessage = 'ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ได้ กรุณาลองใหม่อีกครั้ง';
			liveAnnouncement = statusMessage;
		} finally {
			submitting = false;
		}
	}
</script>

<svelte:head>
	<title>P3GO — สร้างคลิปเว็บตูนพากย์ไทย แนวตั้ง ตัวละครหน้าไม่เพี้ยนด้วย AI</title>
	<link rel="canonical" href="https://p3go.com/" />
	<meta
		name="description"
		content="เว็บ AI สร้างวิดีโอการ์ตูนสั้น/เว็บตูนพากย์ไทยแนวตั้ง สำหรับ TikTok, Reels และ Shorts ล็อกหน้าตัวละครไม่เพี้ยน เสียงพากย์ไทยธรรมชาติ + SFX ตบมุกคมๆ พาดหัวไทยไม่สระลอย"
	/>
	<meta property="og:url" content="https://p3go.com/" />
	<meta property="og:title" content="P3GO — สร้างคลิปเว็บตูนพากย์ไทย แนวตั้ง ด้วย AI" />
	<meta
		property="og:description"
		content="ล็อกหน้าตัวละครประจำช่องไม่เพี้ยนทุกตอน พากย์ไทยธรรมชาติ + SFX ตบมุก พร้อมลง TikTok/Reels/Shorts ทันที"
	/>
	<meta property="og:image" content="https://p3go.com/images/characters/tum.webp" />
	<meta property="og:type" content="website" />
	<meta name="twitter:card" content="summary_large_image" />
	<meta name="twitter:image" content="https://p3go.com/images/characters/tum.webp" />
</svelte:head>

<div class="relative min-h-dvh overflow-x-clip bg-zinc-950 text-zinc-100">
	<!-- Ambient glow -->
	<div
		aria-hidden="true"
		class="pointer-events-none absolute inset-x-0 -top-40 -z-10 mx-auto h-96 max-w-4xl rounded-full bg-gradient-to-tr from-orange-500/20 via-pink-500/15 to-sky-500/20 blur-3xl"
	></div>

	<!-- Header -->
	<header class="sticky top-0 z-30 border-b border-white/10 bg-zinc-950/80 backdrop-blur-md">
		<div class="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
			<a href="/" class="flex items-center gap-2.5 font-bold tracking-tight">
				<span
					class="grid size-8 place-items-center rounded-lg bg-gradient-to-br from-orange-500 to-pink-500 text-sm text-white shadow-lg shadow-orange-500/20"
				>
					▶
				</span>
				<span class="text-base sm:text-lg">
					P3<span class="text-orange-400">GO</span>
				</span>
			</a>

			<nav aria-label="เมนูหลัก" class="hidden items-center gap-6 text-sm text-zinc-300 md:flex">
				<a href="#features" class="transition hover:text-white">จุดเด่น</a>
				<a href="#characters" class="transition hover:text-white">ตัวอย่างตัวละคร</a>
				<a href="#pricing" class="transition hover:text-white">โหมดฟรี vs Pro</a>
			</nav>

			<a
				href="#waitlist"
				class="rounded-full bg-orange-500 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-orange-400 sm:text-sm"
			>
				จองสิทธิ์ใช้ฟรี
			</a>
		</div>
	</header>

	<main>
		<!-- Hero -->
		<section class="mx-auto grid max-w-6xl items-center gap-8 px-4 pt-5 pb-12 sm:gap-12 sm:px-6 sm:pt-12 sm:pb-16 lg:grid-cols-12 lg:pt-20 lg:pb-24">
			<div class="lg:col-span-7">
				<div
					class="mb-3 inline-flex items-center gap-2 rounded-full border border-orange-500/30 bg-orange-500/10 px-3 py-1 text-[11px] font-medium text-orange-300 sm:mb-5 sm:px-3.5 sm:text-xs"
				>
					<span class="size-2 shrink-0 rounded-full bg-orange-400"></span>
					เปิดจอง Early Access — รับเครดิตสร้างคลิปฟรี
				</div>

				<h1 class="text-[26px] leading-snug font-bold tracking-tight text-white sm:text-5xl sm:leading-[1.15]">
					สร้างคลิปเว็บตูนพากย์ไทย <span class="bg-gradient-to-r from-orange-400 via-pink-400 to-amber-300 bg-clip-text text-transparent">แนวตั้ง</span><br />
					ตัวละครหน้าไม่เพี้ยนทุกตอน
				</h1>

				<p class="mt-2.5 max-w-xl text-sm leading-relaxed text-zinc-300 sm:mt-5 sm:text-lg">
					พิมพ์แค่ไอเดียหรือพล็อตสั้นๆ ระบบ AI จัดให้ครบตั้งแต่แตกฉาก ล็อกหน้าตัวละครประจำช่อง
					พากย์เสียงไทยธรรมชาติ + SFX ตบมุกคมๆ พร้อมพาดหัวไทยสวยไม่บังแคปชัน TikTok
				</p>

				<!-- Mobile Above-the-Fold Quick CTA (keeps desktop unchanged) -->
				<div class="mt-4 flex items-center gap-2 sm:hidden">
					<a
						href="#waitlist"
						class="flex-1 rounded-xl bg-gradient-to-r from-orange-500 to-pink-500 px-4 py-3 text-center text-sm font-semibold text-white shadow-lg shadow-orange-500/25 transition active:scale-[0.99]"
					>
						ลองสร้างคลิปฟรีเลย ↓
					</a>
					<a
						href={TIKTOK_DEMO_URL}
						target="_blank"
						rel="noopener noreferrer"
						class="shrink-0 rounded-xl border border-white/15 bg-zinc-900 px-3.5 py-3 text-xs font-semibold text-zinc-100 transition hover:bg-zinc-800"
					>
						▶ ดูตัวอย่าง
					</a>
				</div>

				<!-- 3 USP pills (compact inline chips on mobile, 3 cards on desktop) -->
				<ul class="mt-3.5 flex flex-wrap gap-1.5 text-xs text-zinc-200 sm:mt-6 sm:grid sm:grid-cols-3 sm:gap-2.5 sm:text-sm">
					<li class="flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5 sm:gap-2 sm:rounded-xl sm:px-3 sm:py-2.5">
						<span aria-hidden="true" class="text-orange-400">✓</span>
						<span>ล็อกหน้าตัวละครไม่เพี้ยน</span>
					</li>
					<li class="flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5 sm:gap-2 sm:rounded-xl sm:px-3 sm:py-2.5">
						<span aria-hidden="true" class="text-pink-400">✓</span>
						<span>พากย์ไทย + SFX ตบมุก</span>
					</li>
					<li class="flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5 sm:gap-2 sm:rounded-xl sm:px-3 sm:py-2.5">
						<span aria-hidden="true" class="text-sky-400">✓</span>
						<span>ฟอนต์ไทยไม่สระลอย</span>
					</li>
				</ul>

				<!-- 3-Step Guided Waitlist Form -->
				<div
					id="waitlist"
					class="mt-5 scroll-mt-20 rounded-2xl border border-white/15 bg-zinc-900/80 p-4 shadow-2xl shadow-black/40 sm:mt-8 sm:p-6"
				>
					{#if submitStatus === 'success'}
						<div
							role="status"
							class="rounded-xl border border-emerald-400/30 bg-emerald-500/10 p-4 text-emerald-200"
						>
							<p class="font-semibold text-emerald-300">🎉 {statusMessage}</p>
							<p class="mt-1 text-sm text-emerald-100/80">
								ขอบคุณที่ส่งไอเดียร่วมทดสอบครับ ถ้าอยากส่งพล็อตหรืออีเมลอื่นเพิ่มสามารถกดด้านล่างได้เลย
							</p>
							<button
								type="button"
								onclick={() => {
									submitStatus = 'idle';
									statusMessage = '';
								}}
								class="mt-3 cursor-pointer text-xs font-medium text-emerald-300 underline underline-offset-4 hover:text-emerald-200"
							>
								ส่งไอเดียหรืออีเมลอื่นเพิ่ม
							</button>
						</div>
					{:else}
						<form
							action="/api/waitlist"
							method="POST"
							onsubmit={handleSubmit}
							class="space-y-5"
						>
							<!-- Honeypot anti-spam field -->
							<div class="visually-hidden" aria-hidden="true">
								<label for="website">Website</label>
								<input id="website" name="website" type="text" tabindex="-1" autocomplete="off" />
							</div>
							<input type="hidden" name="utmSource" value={utmSource} />

							<!-- Step 1: Watch real TikTok sample video -->
							<div class="rounded-xl border border-white/10 bg-zinc-950/70 p-4">
								<div class="flex flex-wrap items-center justify-between gap-2">
									<div class="flex items-center gap-2.5">
										<span
											class="grid size-6 shrink-0 place-items-center rounded-full bg-orange-500 text-xs font-bold text-zinc-950"
										>
											1
										</span>
										<p class="text-sm font-semibold text-white">ดูตัวอย่างวิดีโอจริง</p>
									</div>
									<div class="flex items-center gap-2">
										<button
											type="button"
											onclick={() => (showTikTokEmbed = !showTikTokEmbed)}
											class="cursor-pointer rounded-lg border border-orange-400/40 bg-orange-500/15 px-3 py-1.5 text-xs font-medium text-orange-200 transition hover:bg-orange-500/25"
										>
											{showTikTokEmbed ? 'ซ่อนตัวเล่นวิดีโอ' : '▶ เล่นตัวอย่างที่นี่'}
										</button>
										<a
											href={TIKTOK_DEMO_URL}
											target="_blank"
											rel="noopener noreferrer"
											class="rounded-lg border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-zinc-200 transition hover:bg-white/10"
										>
											เปิดบน TikTok ↗
										</a>
									</div>
								</div>
								<p class="mt-1.5 pl-8.5 text-xs text-zinc-400">
									ชมสไตล์ภาพ เสียงพากย์ไทย และจังหวะ SFX ตบมุกจากช่อง <span class="text-zinc-200">@tum.office</span>
								</p>

								{#if showTikTokEmbed}
									<div class="mt-3 overflow-hidden rounded-xl border border-white/10 bg-black">
										<iframe
											src={`https://www.tiktok.com/embed/v2/${TIKTOK_VIDEO_ID}`}
											title="ตัวอย่างคลิปเว็บตูนพากย์ไทย @tum.office"
											class="mx-auto h-[540px] w-full max-w-[325px]"
											allow="encrypted-media; picture-in-picture"
											allowfullscreen
											loading="lazy"
										></iframe>
									</div>
								{/if}
							</div>

							<!-- Step 2: Input video concept or choose genre -->
							<div class="rounded-xl border border-white/10 bg-zinc-950/70 p-4 space-y-3.5">
								<div class="flex items-center gap-2.5">
									<span
										class="grid size-6 shrink-0 place-items-center rounded-full bg-pink-500 text-xs font-bold text-white"
									>
										2
									</span>
									<div>
										<p class="text-sm font-semibold text-white">
											พิมพ์ไอเดีย/พล็อตคลิปแรก หรือเลือกแนวที่อยากทำ — เราจะสร้างให้
										</p>
									</div>
								</div>

								<div class="space-y-3 pl-0 sm:pl-8.5">
									<fieldset>
										<legend class="mb-1.5 text-xs font-medium text-zinc-400">
											อยากทำคลิปแนวไหน?
										</legend>
										<div class="grid grid-cols-2 gap-1.5">
											{#each creatorOptions as option}
												<label
													class="cursor-pointer rounded-lg border px-2.5 py-2 text-center text-xs transition {creatorType ===
													option.value
														? 'border-orange-400/70 bg-orange-500/15 text-orange-200'
														: 'border-white/10 bg-zinc-900/80 text-zinc-300 hover:border-white/25'}"
												>
													<input
														type="radio"
														name="creatorType"
														value={option.value}
														bind:group={creatorType}
														class="sr-only"
													/>
													{option.label}
												</label>
											{/each}
										</div>
									</fieldset>

									<div>
										<div class="flex items-baseline justify-between gap-2">
											<label for="video-concept" class="text-xs font-medium text-zinc-300">
												ไอเดีย/พล็อตคลิปแรกที่อยากสร้าง <span class="text-zinc-500">(ไม่บังคับ)</span>
											</label>
											<span class="text-[11px] tabular-nums text-zinc-500">
												{videoConcept.length}/500
											</span>
										</div>
										<textarea
											id="video-concept"
											name="videoConcept"
											rows="2"
											maxlength="500"
											bind:value={videoConcept}
											placeholder="เช่น ตั้มรีบปิดงานตอน 17:59 แต่ไฟดับลืมกดเซฟ แล้วเจ้าถุงเงินหันมามองแรง..."
											class="mt-1.5 w-full resize-y rounded-xl border border-white/15 bg-zinc-900 px-3.5 py-2.5 text-sm text-white placeholder:text-zinc-500 focus:border-orange-400 focus:outline-none"
										></textarea>
									</div>
								</div>
							</div>

							<!-- Step 3: Email for download link delivery -->
							<div class="rounded-xl border border-white/10 bg-zinc-950/70 p-4 space-y-3">
								<div class="flex items-center gap-2.5">
									<span
										class="grid size-6 shrink-0 place-items-center rounded-full bg-sky-500 text-xs font-bold text-zinc-950"
									>
										3
									</span>
									<label for="waitlist-email" class="text-sm font-semibold text-white">
										ใส่อีเมลสำหรับรับลิงก์ดาวน์โหลดวิดีโอ
									</label>
								</div>

								<div class="space-y-3 pl-0 sm:pl-8.5">
									<span id="email-hint" class="block text-xs text-zinc-400">
										เราจะส่งลิงก์ดาวน์โหลดวิดีโอไปให้ทางอีเมลนี้ทันทีหลังเจนวิดีโอเสร็จ (รูปแบบ: you@example.com)
									</span>

									<div class="flex flex-col gap-2.5 sm:flex-row">
										<div class="flex-1">
											<input
												bind:this={emailInputEl}
												bind:value={email}
												id="waitlist-email"
												name="email"
												type="email"
												required
												autocomplete="email"
												placeholder="name@example.com"
												aria-invalid={emailAriaInvalid}
												aria-describedby={emailDescribedBy}
												onblur={() => syncEmailAria(true)}
												oninput={() => syncEmailAria(false)}
												oninvalid={() => syncEmailAria(false)}
												class="waitlist-input w-full rounded-xl border border-white/15 bg-zinc-900 px-4 py-3 text-sm text-white placeholder:text-zinc-500 focus:border-orange-400 focus:outline-none"
											/>
											<div
												id="email-error"
												class="error-msg mt-1.5 items-center gap-1.5 text-xs text-red-400"
											>
												<span role="img" aria-label="Error">⚠️</span>
												<span>กรุณากรอกอีเมลให้ถูกต้อง เช่น you@example.com</span>
											</div>
										</div>

										<button
											type="submit"
											disabled={submitting}
											class="h-[46px] shrink-0 cursor-pointer rounded-xl bg-gradient-to-r from-orange-500 to-pink-500 px-6 text-sm font-semibold text-white shadow-lg shadow-orange-500/25 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
										>
											{submitting ? 'กำลังส่ง...' : 'ส่งไอเดีย & รับลิงก์ฟรี →'}
										</button>
									</div>

									<fieldset class="pt-1">
										<legend class="mb-1.5 text-xs font-medium text-zinc-400">
											สนใจใช้งานระยะยาวแบบไหน?
										</legend>
										<div class="grid gap-1.5 sm:grid-cols-3">
											{#each planOptions as plan}
												<label
													aria-disabled={plan.disabled}
													class="rounded-lg border px-2.5 py-1.5 text-center text-xs transition {plan.disabled
														? 'cursor-not-allowed border-white/5 bg-zinc-900/40 text-zinc-500 opacity-60'
														: preferredPlan === plan.value
															? 'cursor-pointer border-orange-400/70 bg-orange-500/15 text-orange-200'
															: 'cursor-pointer border-white/10 bg-zinc-900/80 text-zinc-300 hover:border-white/25'}"
												>
													<input
														type="radio"
														name="preferredPlan"
														value={plan.value}
														bind:group={preferredPlan}
														disabled={plan.disabled}
														class="sr-only"
													/>
													{plan.label}
												</label>
											{/each}
										</div>
									</fieldset>
								</div>
							</div>

							{#if submitStatus === 'error' && statusMessage}
								<p role="alert" class="text-xs font-medium text-red-400">
									⚠️ {statusMessage}
								</p>
							{/if}
						</form>
					{/if}
				</div>
			</div>

			<!-- Right column: 9:16 Vertical Phone Preview (LCP image with fetchpriority="high") -->
			<div class="flex flex-col items-center lg:col-span-5">
				<div
					class="relative w-full max-w-[310px] overflow-hidden rounded-[2.25rem] border-[6px] border-zinc-800 bg-zinc-900 shadow-2xl shadow-orange-500/15"
				>
					<!-- 9:16 Canvas -->
					<div class="relative aspect-[9/16] w-full overflow-hidden bg-zinc-950">
						<!-- Top-zone Thai headline & time badge (never collides with TikTok bottom caption) -->
						<div class="absolute inset-x-0 top-0 z-20 bg-gradient-to-b from-black/85 via-black/50 to-transparent px-4 pt-5 pb-8">
							<div class="flex items-center justify-between text-[11px] font-semibold">
								<span class="rounded-full bg-amber-400 px-2.5 py-0.5 text-zinc-950">
									17:59 น. · ออฟฟิศ
								</span>
								<span class="rounded-full border border-white/20 bg-black/50 px-2 py-0.5 text-zinc-200">
									60 FPS · ไม่มีซับบังจอ
								</span>
							</div>
							<p class="mt-2.5 text-center text-lg leading-snug font-bold text-white drop-shadow">
								เมื่อเจ้านายทักก่อนเลิกงาน 1 นาที!
							</p>
						</div>

						<!-- Character artwork -->
						<img
							src={activeCharacter.image}
							alt={`ตัวละคร ${activeCharacter.name} (${activeCharacter.handle}) สไตล์เว็บตูนไทย`}
							width="537"
							height="800"
							fetchpriority="high"
							decoding="async"
							class="h-full w-full object-cover object-top transition duration-300"
						/>

						<!-- Speech bubble & SFX badge (safe above TikTok bottom area) -->
						<div class="absolute inset-x-3 bottom-14 z-20 rounded-2xl border border-white/20 bg-zinc-950/85 p-3 backdrop-blur-md">
							<div class="flex items-center justify-between gap-2 text-[11px]">
								<span class="font-semibold text-orange-300">
									{activeCharacter.name} ({activeCharacter.handle})
								</span>
								<span class="rounded bg-pink-500/20 px-1.5 py-0.5 text-[10px] font-medium text-pink-300">
									🔊 SFX: ตึกโป๊ะ!
								</span>
							</div>
							<p class="mt-1 text-xs leading-relaxed text-zinc-100">
								{activeCharacter.quote}
							</p>
						</div>

						<!-- Safe zone indicator for TikTok caption -->
						<div class="absolute inset-x-0 bottom-0 z-10 flex h-11 items-center justify-center bg-gradient-to-t from-black/90 to-transparent text-[10px] text-zinc-400">
							เว้นโซนล่างโล่ง ไม่บังแถบแคปชัน TikTok / Reels
						</div>
					</div>
				</div>

				<!-- Interactive character switcher -->
				<div class="mt-4 flex items-center gap-2" role="tablist" aria-label="สลับดูตัวละครตัวอย่าง">
					{#each characters as char, idx}
						<button
							type="button"
							role="tab"
							aria-selected={activeCharacterIndex === idx}
							onclick={() => (activeCharacterIndex = idx)}
							class="cursor-pointer rounded-full border px-3.5 py-1.5 text-xs font-medium transition {activeCharacterIndex ===
							idx
								? 'border-orange-400 bg-orange-500/20 text-orange-200'
								: 'border-white/15 bg-zinc-900 text-zinc-400 hover:border-white/30 hover:text-zinc-200'}"
						>
							{char.name}
						</button>
					{/each}
				</div>
			</div>
		</section>

		<!-- 3 Key Differentiators -->
		<section id="features" class="border-t border-white/10 bg-zinc-900/40 py-16 sm:py-20">
			<div class="mx-auto max-w-6xl px-4 sm:px-6">
				<div class="max-w-2xl">
					<h2 class="text-2xl font-bold text-white sm:text-3xl">
						ออกแบบมาเพื่อครีเอเตอร์ไทยโดยเฉพาะ
					</h2>
				</div>

				<div class="mt-10 grid gap-5 md:grid-cols-3">
					<article class="rounded-2xl border border-white/10 bg-zinc-950/70 p-6">
						<div class="mb-3 inline-flex size-10 items-center justify-center rounded-xl bg-orange-500/15 text-lg text-orange-400">
							🎭
						</div>
						<h3 class="text-lg font-semibold text-white">1. Master Character Lock</h3>
						<p class="mt-2 text-sm leading-relaxed text-zinc-400">
							สร้างตัวละครประจำช่องครั้งเดียว ใช้ซ้ำได้ทุกตอน หน้าตา ทรงผม และชุดไม่เพี้ยนข้ามฉาก
							พร้อมระบบ Vision QA ตรวจภาพให้อัตโนมัติก่อนเรนเดอร์
						</p>
					</article>

					<article class="rounded-2xl border border-white/10 bg-zinc-950/70 p-6">
						<div class="mb-3 inline-flex size-10 items-center justify-center rounded-xl bg-pink-500/15 text-lg text-pink-400">
							🎙️
						</div>
						<h3 class="text-lg font-semibold text-white">2. พากย์ไทยธรรมชาติ + SFX ตบมุก</h3>
						<p class="mt-2 text-sm leading-relaxed text-zinc-400">
							แยกเสียงพากย์ตามตัวละคร จังหวะพูดกระชับ ไม่ยืดเยื้อ ใส่เอฟเฟกต์เสียงตบมุกคมๆ
							ตรงจังหวะโดยไม่ต้องพึ่งเพลง BGM ที่เสี่ยงติดลิขสิทธิ์
						</p>
					</article>

					<article class="rounded-2xl border border-white/10 bg-zinc-950/70 p-6">
						<div class="mb-3 inline-flex size-10 items-center justify-center rounded-xl bg-sky-500/15 text-lg text-sky-400">
							✨
						</div>
						<h3 class="text-lg font-semibold text-white">3. พาดหัวไทยสวย ไม่บังแคปชัน</h3>
						<p class="mt-2 text-sm leading-relaxed text-zinc-400">
							จัดวางพาดหัวและป้ายบอกเวลาไว้โซนบนสุด สระวรรณยุกต์ไทยไม่ลอย
							เว้นโซนล่างสะอาดตาไม่ชนกับแคปชันและปุ่มกดไลก์บน TikTok
						</p>
					</article>
				</div>
			</div>
		</section>

		<!-- Cast Showcase (Master Characters) -->
		<section id="characters" class="py-16 sm:py-20">
			<div class="mx-auto max-w-6xl px-4 sm:px-6">
				<div class="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
					<div>
						<h2 class="text-2xl font-bold text-white sm:text-3xl">
							ตัวอย่างแก๊งตัวละครที่ล็อกหน้าไว้แล้ว
						</h2>
						<p class="mt-2 text-sm text-zinc-400 sm:text-base">
							สร้างเป็นซีรีส์ต่อตอนได้ทันที — หรืออัปโหลด/ออกแบบตัวละครประจำช่องของคุณเองในโหมด Pro
						</p>
					</div>
				</div>

				<div class="mt-8 grid gap-6 sm:grid-cols-3">
					{#each characters as char}
						<article
							class="group overflow-hidden rounded-2xl border bg-gradient-to-b {char.accent} p-4 transition hover:-translate-y-1"
						>
							<div class="overflow-hidden rounded-xl bg-zinc-950">
								<img
									src={char.image}
									alt={`Character sheet ${char.name} (${char.handle})`}
									width="537"
									height="800"
									loading="lazy"
									decoding="async"
									class="aspect-[3/4] w-full object-cover object-top transition duration-300 group-hover:scale-[1.03]"
								/>
							</div>
							<div class="mt-4">
								<div class="flex items-center justify-between gap-2">
									<h3 class="text-lg font-bold text-white">{char.name}</h3>
									<span class="rounded-md bg-black/40 px-2 py-0.5 font-mono text-[11px] text-zinc-300">
										{char.handle}
									</span>
								</div>
								<p class="mt-0.5 text-xs text-zinc-300">{char.role}</p>
								<p class="mt-2 text-xs text-zinc-400">{char.badge}</p>
							</div>
						</article>
					{/each}
				</div>
			</div>
		</section>

		<!-- Free vs Pro Mode -->
		<section id="pricing" class="border-t border-white/10 bg-zinc-900/40 py-16 sm:py-20">
			<div class="mx-auto max-w-5xl px-4 sm:px-6">
				<div class="text-center">
					<h2 class="text-2xl font-bold text-white sm:text-3xl">เริ่มใช้งานฟรี อัปเกรดเมื่อพร้อมปั้นช่องจริงจัง</h2>
					<p class="mt-2 text-sm text-zinc-400 sm:text-base">
						รองรับเติมเครดิตผ่าน PromptPay QR ไม่มีผูกมัดรายเดือน
					</p>
				</div>

				<div class="mt-10 grid gap-6 md:grid-cols-2">
					<div class="flex flex-col justify-between rounded-2xl border border-orange-400/40 bg-gradient-to-b from-orange-500/10 to-zinc-950/90 p-6">
						<div>
							<div class="flex items-center justify-between gap-2">
								<h3 class="text-lg font-bold text-white">Free Mode (คลังฉากสำเร็จรูป)</h3>
								<span class="rounded-full bg-orange-500 px-3 py-1 text-xs font-semibold text-zinc-950">
									เปิดให้ใช้ฟรีตอนนี้
								</span>
							</div>
							<p class="mt-2 text-sm text-zinc-300">เหมาะสำหรับลองปั้นคลิปแรกและทดสอบไอเดียบทพากย์</p>
							<ul class="mt-5 space-y-2.5 text-sm text-zinc-200">
								<li>✓ เลือกตัวละครและฉากจากคลัง Puppet / Sprite</li>
								<li>✓ เสียงพากย์ไทยธรรมชาติ + SFX ตบมุก</li>
								<li>✓ ความละเอียด 720p 30 FPS (15–20 วินาที)</li>
								<li>✓ รับ Welcome Credits ทันทีที่เปิดรอบทดลอง</li>
							</ul>
						</div>
						<a
							href="#waitlist"
							class="mt-6 inline-flex w-full items-center justify-center rounded-xl bg-gradient-to-r from-orange-500 to-pink-500 px-4 py-2.5 text-sm font-semibold text-white transition hover:brightness-110"
						>
							ลองสร้างคลิปฟรีตอนนี้ ↑
						</a>
					</div>

					<div
						aria-disabled="true"
						class="flex flex-col justify-between rounded-2xl border border-white/10 bg-zinc-950/50 p-6 opacity-60"
					>
						<div>
							<div class="flex items-center justify-between gap-2">
								<h3 class="text-lg font-bold text-zinc-300">Pro Mode (AI วาดฉากอิสระ)</h3>
								<span class="rounded-full border border-white/15 bg-zinc-800 px-3 py-1 text-xs font-semibold text-zinc-400">
									เร็วๆ นี้
								</span>
							</div>
							<p class="mt-2 text-sm text-zinc-400">สำหรับครีเอเตอร์และร้านค้าที่ต้องการคุณภาพระดับลงช่องหลัก</p>
							<ul class="mt-5 space-y-2.5 text-sm text-zinc-400">
								<li>✓ AI วาดฉากใหม่ตามพล็อตอิสระทุกตอน</li>
								<li>✓ บันทึก Master Character ประจำช่องถาวร</li>
								<li>✓ 1080×1920 Full HD 60 FPS คมชัดระดับลงช่องหลัก</li>
								<li>✓ เรนเดอร์บน Cloud แล้วส่งลิงก์ดาวน์โหลดเข้าอีเมลทันที</li>
							</ul>
						</div>
						<button
							type="button"
							disabled
							class="mt-6 w-full cursor-not-allowed rounded-xl border border-white/10 bg-zinc-900 px-4 py-2.5 text-sm font-semibold text-zinc-500"
						>
							ยังไม่เปิดให้บริการ (Coming Soon)
						</button>
					</div>
				</div>

				<div class="mt-10 text-center">
					<a
						href="#waitlist"
						class="inline-flex items-center gap-2 rounded-full bg-white px-6 py-3 text-sm font-semibold text-zinc-950 transition hover:bg-zinc-200"
					>
						จองสิทธิ์ Early Access ฟรีตอนนี้ ↑
					</a>
				</div>
			</div>
		</section>
	</main>

	<footer class="border-t border-white/10 py-8 text-center text-xs text-zinc-500">
		<div class="mx-auto max-w-6xl px-4 sm:px-6">
			<p>© 2026 P3GO — สร้างคลิปเว็บตูนพากย์ไทยแนวตั้งด้วย AI (p3go.com)</p>
		</div>
	</footer>

	<!-- Single polite live region for accessible validation & form status announcements -->
	<div aria-live="polite" class="visually-hidden">{liveAnnouncement}</div>
</div>
