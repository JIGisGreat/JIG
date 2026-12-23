/* `npm run perf -- imports`: a large import, and the window settling after it (H133). A package
   of 1,000 workflows, each a copy of Text Basics, imported, updated to a newer version that
   changes them all, and its import removed, each from the window as its Import dialog asks:
   the engine's own time (the request's), then the window's until it settles, and how many
   requests it made in between. */

import { engineCall as call } from '../scratch-env.mjs';
import { act } from './timing.mjs';

const COUNT = 1000;

/** The package, as a JSON file: its workflows Text Basics renamed, at `version`. */
export function thousand(base, version) {
	const workflows = {};
	for (let i = 0; i < COUNT; i++) {
		const id = `perf-import-${i}`;
		workflows[id] = { ...base, id, name: `Imported ${i} (${version})`, catalogue: '' };
	}
	return { format: 'jig.package', version: 2, name: 'A thousand', package: { id: 'perf-thousand', version }, contents: { workflows } };
}

/** A request from the page, signed in as the window is: its time, and what it gave. */
export async function posted(page, path, body, method = 'POST') {
	return page.evaluate(
		async ({ path, body, method }) => {
			const t = performance.now();
			const res = await fetch(path, { method, headers: { 'content-type': 'application/json', 'x-jig-client': 'perf' }, body: body && JSON.stringify(body) });
			const got = await res.json();
			if (!res.ok) throw new Error(`${path}: ${res.status} ${JSON.stringify(got).slice(0, 300)}`);
			return { ms: performance.now() - t, got };
		},
		{ path, body, method }
	);
}

/** What the window does, as the measurement sees it: the requests it made and has open, and
    when the last came or ended; the announcements it heard are counted in the page. */
const seen = { requests: 0, open: 0, last: 0, paths: {} };
const QUIET = 500;

/** Each `changed` message on the window's event socket counted, and when the last came. */
function hearing() {
	const Socket = window.WebSocket;
	window.__heard = { n: 0, at: 0, kinds: {} };
	window.WebSocket = class extends Socket {
		constructor(...args) {
			super(...args);
			this.addEventListener('open', () => (window.__connected = true));
			this.addEventListener('message', (m) => {
				if (typeof m.data !== 'string' || !m.data.startsWith('{"type":"changed"')) return;
				const h = window.__heard;
				const c = JSON.parse(m.data);
				const kind = `${c.what}${c.action ? ` ${c.action}` : ''}${c.by ? ` by ${c.by.kind}` : ''}`;
				h.n++, (h.at = performance.now()), (h.kinds[kind] = (h.kinds[kind] ?? 0) + 1);
			});
		}
	};
}
/** Announcements heard so far, and how long since the last, in the page's time. */
const heard = (page) => page.evaluate(() => ({ n: window.__heard.n, since: performance.now() - window.__heard.at, kinds: window.__heard.kinds }));

/** Time `fn`, a request from the window: the engine's part, then the window's until it's quiet
    (no request open, none made and no announcement heard for half a second, two frames drawn).
    `act`'s wait for the network to idle can't tell: the announcements come after the response. */
async function timed(page, name, fn) {
	const was = { requests: seen.requests, heard: (await heard(page)).n };
	await page.evaluate(() => (window.__heard.kinds = {}));
	let kinds = {};
	seen.paths = {};
	let engine = 0;
	let got;
	let n = 0;
	const t = performance.now();
	await act(page, name, async () => {
		({ ms: engine, got } = await fn());
		for (const until = performance.now() + 120_000; performance.now() < until; await page.waitForTimeout(50)) {
			const h = await heard(page);
			(n = h.n), (kinds = h.kinds);
			if (!seen.open && performance.now() - seen.last >= QUIET && h.since >= QUIET) break;
		}
	});
	const wall = performance.now() - t - QUIET;
	const window = Math.max(0, wall - engine);
	console.log(
		`  ${''.padEnd(44)} engine ${engine.toFixed(0).padStart(5)} ms   window ${window.toFixed(0).padStart(5)} ms   requests ${seen.requests - was.requests}   announcements ${n - was.heard}`
	);
	const most = Object.entries(seen.paths).sort((a, b) => b[1] - a[1]).slice(0, 4);
	if (most.length) console.log(`  ${''.padEnd(44)} most asked: ${most.map(([p, n]) => `${p} ${n}`).join(', ')}`);
	const told = Object.entries(kinds).sort((a, b) => b[1] - a[1]).slice(0, 4);
	if (told.length) console.log(`  ${''.padEnd(44)} most heard: ${told.map(([k, n]) => `${k} ${n}`).join(', ')}`);
	return got;
}

export async function imports({ page, engine }) {
	// Loaded again, to hear its event socket from the start.
	const now = () => (seen.last = performance.now());
	await page.addInitScript(hearing);
	page.on('request', (r) => {
		const path = `${r.method()} ${new URL(r.url()).pathname}`;
		seen.paths[path] = (seen.paths[path] ?? 0) + 1;
		seen.requests++, seen.open++, now();
	});
	const ended = () => (seen.open--, now());
	page.on('requestfinished', ended);
	page.on('requestfailed', ended);
	await page.reload();
	await page.getByRole('toolbar', { name: 'Node Editor header' }).first().waitFor();
	await page.waitForLoadState('networkidle');
	await page.waitForFunction(() => window.__connected);
	const base = await call(engine, 'GET', '/api/workflows/default-text-basics');
	await timed(page, `import ${COUNT} workflows`, () =>
		posted(page, '/api/import', { data: thousand(base, '1.0.0'), name: 'thousand.json', conflict: 'keep_both', allow_untrusted: true })
	);
	const updated = await timed(page, `update them to a newer version`, () =>
		posted(page, '/api/import', { data: thousand(base, '1.1.0'), name: 'thousand.json', conflict: 'ask', allow_untrusted: true, update: true })
	);
	await timed(page, `remove the import (${COUNT} deleted)`, () => posted(page, `/api/imports/${updated.import}`, undefined, 'DELETE'));
}
