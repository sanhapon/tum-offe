import type { Handle } from '@sveltejs/kit/hooks';

const BOT_PROBE_PATTERN =
	/(?:^|\/)(?:wp-(?:admin|content|includes|login)|xmlrpc\.php|cgi-bin|\.env|\.git|\.DS_Store|phpmyadmin|vendor\/phpunit)|\.(?:php|asp|aspx|jsp|cgi|sql|bak)$/i;

export const handle: Handle = async ({ event, resolve }) => {
	// Fast-reject automated vulnerability scanner probes without rendering SvelteKit error pages
	if (BOT_PROBE_PATTERN.test(event.url.pathname)) {
		return new Response(null, {
			status: 404,
			headers: {
				'cache-control': 'public, max-age=86400'
			}
		});
	}

	return resolve(event);
};
