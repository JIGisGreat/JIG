/* `npm run perf`: starts a scratch engine on 8731 and the editor on 5199 (never the developer's
   engine on 8730), fills it with a lot of data, measures, and stops them. See README.md. */

import { chromium } from '@playwright/test';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { outsideScratch, portInUse, scratchEnv, scratchProcesses, signUp, TEST_DEFAULTS } from '../scratch-env.mjs';
import { MEASURES } from './measures.mjs';
import { watch } from './timing.mjs';
import { ACTIONS, profile, trace } from './profile.mjs';
import { SEEDS } from './seed.mjs';

const ENGINE = 'http://127.0.0.1:8731';
const EDITOR = 'http://localhost:5199';

const args = process.argv.slice(2);
const option = (name) => {
	const i = args.indexOf(name);
	if (i < 0) return undefined;
	const [value] = args.splice(i, 2).slice(1);
	return value;
};
const flag = (name) => {
	const i = args.indexOf(name);
	if (i >= 0) args.splice(i, 1);
	return i >= 0;
};
const throttle = Number(option('--throttle') ?? 1);
const gpu = flag('--gpu');
const traced = option('--trace');
const profiled = option('--profile') ?? traced;
const names = args.length ? args : Object.keys(MEASURES);
for (const n of names) if (!MEASURES[n]) throw new Error(`No measurement “${n}”: ${Object.keys(MEASURES).join(', ')}`);
if (profiled && !ACTIONS[profiled]) throw new Error(`No action “${profiled}” to profile: ${Object.keys(ACTIONS).join(', ')}`);

for (const port of [8731, 5199]) if (await portInUse(port)) throw new Error(`Port ${port} is in use: stop what's on it first.`);

const home = mkdtempSync(join(tmpdir(), 'jig-perf-'));
const { start: run, stop } = scratchProcesses(home);
const start = (command, env) => run(command, [], env, { shell: true });

async function ready(url) {
	for (let t = Date.now(); Date.now() - t < 120_000; ) {
		try {
			if ((await fetch(url)).ok) return;
		} catch {
			// Not up yet.
		}
		await new Promise((r) => setTimeout(r, 250));
	}
	throw new Error(`${url} didn't answer`);
}

try {
	// A home of its own, no real Ollama server and the browser suite's defaults, as it has; and its
	// Chromium, Playwright's headless shell opening the publish page on Vite, for publishing.
	const shell = chromium.executablePath().replace(/chromium-(\d+)\/chrome-linux64\/chrome$/, 'chromium_headless_shell-$1/chrome-headless-shell-linux64/chrome-headless-shell');
	start('uv run --project engine jig --port 8731', { ...scratchEnv(home), JIG_DEFAULTS_DIR: TEST_DEFAULTS, JIG_CHROMIUM: shell, JIG_DEV_EDITOR: EDITOR });
	start('npx vite dev --port 5199 --strictPort', { JIG_ENGINE_URL: ENGINE });
	await ready(ENGINE + '/api/health');
	await ready(EDITOR);
	// Its account, and the browser signed in with setup's session
	// (docs/architecture/sign-in/README.md).
	const { cookie, sessionKey } = await signUp(ENGINE, home);
	const health = await (await fetch(EDITOR + '/api/health', { headers: { cookie: `${cookie.name}=${cookie.value}`, 'x-jig-session': sessionKey } })).json();
	const outside = outsideScratch(health, home);
	if (outside.length) throw new Error(`The editor on 5199 isn't using the scratch engine: ${outside.join(', ')}`);

	// In SEEDS' order, whatever the measures': Long chat comes after the 500 chats, so it's among
	// the 30 most recent that the chat browser lists. Find Anything's 2,000 of each kind would push
	// it out and slow every measurement after them, and so would 50,000 contacts, so they're seeded
	// last, each just before the measurements that need it, which run last, in LATE's order.
	const LATE = ['find', 'contacts'];
	const wanted = new Set(profiled ? ACTIONS[profiled].seeds : names.flatMap((n) => MEASURES[n].seeds));
	const late = (s) => LATE.includes(s) && !profiled;
	const seed = async (keep) => {
		for (const s of Object.keys(SEEDS).filter((k) => wanted.has(k) && keep(k))) console.log('seeded', await SEEDS[s](ENGINE));
	};
	await seed((s) => !late(s));
	const lateOf = (n) => LATE.findIndex((s) => !profiled && MEASURES[n].seeds.includes(s));
	const ordered = [-1, ...LATE.keys()].flatMap((i) => names.filter((n) => lateOf(n) === i));

	// Headless Chromium draws WebGL in software (SwiftShader); with --gpu, the full Chromium in its
	// new headless mode, on the GPU through Vulkan, as a browser on the desktop would.
	const browser = await chromium.launch(gpu ? { channel: 'chromium', args: ['--ignore-gpu-blocklist', '--use-angle=vulkan', '--enable-features=Vulkan', '--disable-vulkan-surface'] } : {});
	const context = await browser.newContext({ viewport: { width: 1400, height: 850 } });
	await context.addCookies([{ ...cookie, url: EDITOR, httpOnly: true, sameSite: 'Strict' }]);
	// The session's other half, the page's key, kept where the editor keeps it (`session-key.ts`).
	await context.addInitScript((key) => {
		try {
			localStorage.setItem('jig.session', key);
		} catch {
			// A page without storage (about:blank).
		}
	}, sessionKey);
	const page = await context.newPage();
	const cdp = await page.context().newCDPSession(page);
	await page.addInitScript(() => {
		window.__long = 0;
		new PerformanceObserver((l) => {
			for (const e of l.getEntries()) window.__long += e.duration;
		}).observe({ type: 'longtask', buffered: false });
	});
	await watch(page, cdp);
	page.on('pageerror', (e) => console.log('  page error:', String(e).slice(0, 200)));

	// The window saves the layout half a second after it stops changing: the layout saves still
	// going, and when the last one ended.
	let saving = 0;
	let saved = 0;
	const layoutSave = (r) => r.method() === 'PUT' && r.url().endsWith('/api/layout');
	const ended = (r) => {
		if (layoutSave(r)) saving--, (saved = Date.now());
	};
	page.on('request', (r) => layoutSave(r) && saving++);
	page.on('requestfinished', ended);
	page.on('requestfailed', ended);

	/** The Layout workspace's top area as a Node Editor showing Text Basics. */
	const layout = async () => {
		// Let the last measure's switch back to the Node Editor be saved before loading again.
		const from = Date.now();
		while (saving || Date.now() - Math.max(from, saved) < 1000) await page.waitForTimeout(100);
		await page.goto(EDITOR + '/');
		await page.getByRole('tab', { name: 'Layout' }).click();
		await page.getByRole('toolbar', { name: 'Node Editor header' }).first().waitFor();
		await page.waitForLoadState('networkidle');
		await page.waitForTimeout(500);
	};
	// The dev server compiles the editor on the first visit: not part of any measurement.
	await layout();
	if (throttle > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate: throttle });
	console.log(`CPU ${throttle > 1 ? `at 1/${throttle} speed` : 'at full speed'}`);

	if (profiled) {
		await layout();
		console.log(`${traced ? 'trace' : 'profile'} ${profiled}`);
		if (traced) await trace(browser, page, ACTIONS[profiled]);
		else await profile(page, cdp, ACTIONS[profiled]);
	} else {
		const seeded = new Set();
		for (const name of ordered) {
			for (const s of MEASURES[name].seeds.filter((s) => late(s) && !seeded.has(s))) seeded.add(s), await seed((k) => k === s);
			console.log(name);
			if (!MEASURES[name].engineOnly) await layout();
			await MEASURES[name].run({ page, engine: ENGINE });
		}
	}
	await browser.close();
} finally {
	await stop();
}
