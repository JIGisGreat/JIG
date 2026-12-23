/* How `npm run perf` times what it does, and prints it: until the page settles, frame by frame,
   or a click's own time over several tries. */

/** Two frames: what was changed has been drawn. */
export const frames = (page) => page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));

/** Chrome's running totals of main-thread time, in ms: script, style, layout. */
async function metrics(page) {
	const cdp = sessions.get(page);
	const { metrics } = await cdp.send('Performance.getMetrics');
	const m = Object.fromEntries(metrics.map((x) => [x.name, x.value * 1000]));
	return { script: m.ScriptDuration, style: m.RecalcStyleDuration, layout: m.LayoutDuration };
}
const sessions = new WeakMap();
/** Let `act` read Chrome's metrics for this page. */
export async function watch(page, cdp) {
	await cdp.send('Performance.enable');
	sessions.set(page, cdp);
}

/** Time `fn` until the page settles (no requests, two frames): the long tasks during it, and how
    much of the main thread's time went to script, style and layout. Gives the time, in ms. */
export async function act(page, name, fn) {
	await page.evaluate(() => (window.__long = 0));
	const before = await metrics(page);
	const t = performance.now();
	await fn();
	await page.waitForLoadState('networkidle');
	await frames(page);
	const wall = performance.now() - t;
	const after = await metrics(page);
	const long = await page.evaluate(() => window.__long);
	const ms = (k) => (after[k] - before[k]).toFixed(0).padStart(5);
	console.log(
		`  ${name.padEnd(44)} settle ${wall.toFixed(0).padStart(5)} ms   long tasks ${long.toFixed(0).padStart(5)} ms   script ${ms('script')}  style ${ms('style')}  layout ${ms('layout')}`
	);
	return wall;
}

/** Frame times while `fn` runs (panning, dragging). */
export async function fps(page, name, fn) {
	await page.evaluate(() => {
		window.__f = [];
		window.__run = true;
		let last = performance.now();
		const tick = (now) => {
			window.__f.push(now - last);
			last = now;
			if (window.__run) requestAnimationFrame(tick);
		};
		requestAnimationFrame(tick);
	});
	await fn();
	const f = await page.evaluate(() => {
		window.__run = false;
		return window.__f.slice(2);
	});
	f.sort((a, b) => a - b);
	const q = (p) => f[Math.min(f.length - 1, Math.floor(f.length * p))].toFixed(0);
	console.log(`  ${name.padEnd(44)} frames ${String(f.length).padStart(4)}   p50 ${q(0.5)} ms   p95 ${q(0.95)} ms   max ${q(1)} ms`);
}

/** Nothing done for `ms`: the frame times, and the main thread's script, style and layout a
    second, what something drawn all the time costs (background effects). */
export async function idle(page, name, ms = 3000) {
	const before = await metrics(page);
	await fps(page, name, () => page.waitForTimeout(ms));
	const after = await metrics(page);
	const per = (k) => ((after[k] - before[k]) / (ms / 1000)).toFixed(0).padStart(4);
	console.log(`  ${''.padEnd(44)} a second: script ${per('script')} ms  style ${per('style')} ms  layout ${per('layout')} ms`);
}

/** Click, then two frames: ms, timed in the page. */
export async function clicked(page, locator) {
	const el = await locator.elementHandle();
	return page.evaluate(async (el) => {
		const t = performance.now();
		el.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
		await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
		return performance.now() - t;
	}, el);
}

export async function median(name, n, fn) {
	const xs = [];
	for (let i = 0; i < n; i++) xs.push(await fn());
	xs.sort((a, b) => a - b);
	console.log(`  ${name.padEnd(44)} median ${xs[Math.floor(n / 2)].toFixed(0).padStart(5)} ms   min ${xs[0].toFixed(0)}   max ${xs[n - 1].toFixed(0)}`);
}
