// See https://svelte.dev/docs/kit/types#app.d.ts
declare namespace Cloudflare {
	interface Env {
		ASSETS: Fetcher;
		GOOGLE_SHEETS_WEBHOOK_URL?: string;
		GOOGLE_SHEETS_WEBHOOK_SECRET?: string;
		MODAL_RENDER_WEBHOOK_URL?: string;
		MODAL_WEBHOOK_SECRET?: string;
	}
}

declare module 'cloudflare:workers' {
	export const env: Cloudflare.Env;
	export function waitUntil(promise: Promise<unknown>): void;
}
