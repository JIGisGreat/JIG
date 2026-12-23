/* `npm run perf -- effects`: background effects at scale (F23f,
   docs/editors/window/backgrounds.md#effect-settings). Every editor's background is a stack of
   seven effects that move, set in Preferences' level of the saved layout; then Big Canvas, 50
   windows each showing them. Nothing is done while each is timed: what's drawn all the time is the
   cost. */

import { act, idle } from './timing.mjs';
import { bigCanvas } from './canvas.mjs';

const STACK = [
	{ id: 'eperf1', effect: 'grid', pulses: 'many' },
	{ id: 'eperf2', effect: 'rain', amount: 'dense' },
	{ id: 'eperf3', effect: 'particles', amount: 'dense' },
	{ id: 'eperf4', effect: 'code', amount: 'dense' },
	{ id: 'eperf5', effect: 'snow', amount: 'dense', wind: 'left' },
	{ id: 'eperf6', effect: 'grain', moving: true },
	{ id: 'eperf7', effect: 'scanlines', moving: true }
];

/** Every editor's effects, or none, through the saved layout, and the window loaded again. */
async function stack(page, layers) {
	// The window's own save of a change just made (a tab clicked) lands first: one still waiting
	// is sent as the page is left (E118), and would write the stack before this one back.
	await page.waitForTimeout(800);
	await page.evaluate(async (layers) => {
		const layout = await (await fetch('/api/layout')).json();
		layout.appearance.background = { ...layout.appearance.background, layers };
		const r = await fetch('/api/layout', { method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify(layout) });
		if (!r.ok) throw new Error(`PUT /api/layout: ${r.status}`);
	}, layers);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).waitFor();
	await page.waitForLoadState('networkidle');
}

/** The window hidden, or shown again, as switching away from its tab does. */
const hide = (page, hidden) =>
	page.evaluate((hidden) => {
		Object.defineProperty(document, 'hidden', { value: hidden, configurable: true });
		document.dispatchEvent(new Event('visibilitychange'));
	}, hidden);

/** How many effects are drawn on a canvas. */
const canvases = (page) => page.locator('.bd canvas').count();

export async function effects({ page }) {
	await bigCanvas(page);
	await idle(page, 'Layout, no effects');
	await stack(page, STACK);
	console.log(`  ${STACK.length} effects in each area, ${await canvases(page)} canvases`);
	await idle(page, 'Layout, every area stacked');
	await hide(page, true);
	await page.waitForTimeout(500);
	await idle(page, 'Layout, the window hidden');
	await hide(page, false);
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await page.waitForTimeout(500);
	await idle(page, 'Layout, Reduce Motion (the system\'s)');
	await page.emulateMedia({ reducedMotion: 'no-preference' });

	await act(page, 'open Big Canvas (50 windows stacked)', () => page.getByRole('tab', { name: 'Big Canvas' }).click());
	const paused = await page.locator('.bd.is-paused').count();
	console.log(`  ${await page.locator('.bd').count()} backgrounds, ${paused} paused (out of view)`);
	await idle(page, 'Big Canvas, at 100%');
	await page.getByRole('tab', { name: 'Layout' }).click();

	// Each alone, to find what costs most.
	for (const layer of STACK) {
		await stack(page, [layer]);
		await page.getByRole('tab', { name: 'Big Canvas' }).click();
		await page.waitForTimeout(500);
		await idle(page, `Big Canvas, ${layer.effect} alone`, 2000);
		await page.getByRole('tab', { name: 'Layout' }).click();
	}
	await stack(page, []);
}
