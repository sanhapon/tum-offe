// See https://svelte.dev/docs/kit/types#app.d.ts
// for information about these interfaces
declare global {
	namespace App {
		interface Platform {
			env: {
				ASSETS: Fetcher;
				GOOGLE_SHEETS_WEBHOOK_URL?: string;
				GOOGLE_SHEETS_WEBHOOK_SECRET?: string;
			};
			cf: CfProperties;
			ctx: ExecutionContext;
		}
	}
}

export {};
