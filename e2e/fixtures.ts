/* What every test shares: a fresh install before it starts, Iconify's API answered here, and a
   failure for any error the page throws or logs while it runs, or a stale derived Svelte warns of. */

import { test as base, expect, type APIRequestContext, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { outsideScratch, totp } from '../scripts/scratch-env.mjs';

export { expect };

/** Icon sets the editor doesn't bundle come from Iconify's API (or its two mirrors); a test
    doesn't reach the internet, so each icon asked for is a plain square. Every test's page has
    it; a second page a test opens calls it. */
export async function squareIcons(page: Page): Promise<void> {
	await page.route(/^https:\/\/api\.(iconify\.design|simplesvg\.com|unisvg\.com)\//, (route) => {
		const url = new URL(route.request().url());
		const prefix = url.pathname.slice(1).replace(/\.json$/, '');
		const names = (url.searchParams.get('icons') ?? '').split(',').filter(Boolean);
		const icons = Object.fromEntries(names.map((n) => [n, { body: '<rect width="24" height="24" fill="currentColor"/>' }]));
		return route.fulfill({ json: { prefix, width: 24, height: 24, icons }, headers: { 'Access-Control-Allow-Origin': '*' } });
	});
}

/** The session's page key setup gave (global-setup.ts), which the tests' own requests send beside
    its cookie, as the editor does (docs/architecture/sign-in/sessions.md#sessions). */
export function sessionHeaders(): Record<string, string> {
	const { session_key } = JSON.parse(readFileSync(join(process.env.JIG_E2E_HOME ?? '', 'account.json'), 'utf8')) as { session_key: string };
	return { 'x-jig-session': session_key };
}

/** Start the page signed out: no cookie. The key the page kept is left: without the cookie it's
    no session, and signing in replaces it. */
export async function signedOutHere(page: Page): Promise<void> {
	await page.context().clearCookies();
}

export const test = base.extend<{ errors: string[] }>({
	// The page sends the key the editor keeps in its `localStorage` (global-setup.ts), so a request
	// of the editor's missing it fails a test. The tests' own calls, `request` and `page.request`,
	// send it as a header of theirs.
	page: async ({ page }, use) => {
		const own = page.request;
		const keyed = new Proxy(own, {
			get(target, name) {
				const call = Reflect.get(target, name, target);
				if (typeof call !== 'function' || !['get', 'post', 'put', 'patch', 'delete', 'head', 'fetch'].includes(String(name))) return call;
				return (url: string, options: { headers?: Record<string, string> } = {}) =>
					call.call(target, url, { ...options, headers: { ...sessionHeaders(), ...options.headers } });
			}
		});
		Object.defineProperty(page, 'request', { value: keyed });
		await use(page);
	},
	request: async ({ playwright, baseURL, storageState }, use) => {
		const request = await playwright.request.newContext({ baseURL, storageState, extraHTTPHeaders: sessionHeaders() });
		await use(request);
		await request.dispose();
	},
	errors: [
		async ({ page, request }, use) => {
			// Start over, as Preferences › Delete Everything does: the defaults, and nothing else.
			// Only on the scratch engine, checked each time, not only as the run starts. Confirmed by
			// the authenticator's code, worked out from the seed setup kept (global-setup.ts).
			const home = process.env.JIG_E2E_HOME ?? '';
			const health = await (await request.get('/api/health')).json();
			const outside = outsideScratch(health, home);
			if (!home || outside.length) throw new Error(`Not the scratch engine, so nothing is deleted: ${outside.join(', ')}`);
			const { seed } = JSON.parse(readFileSync(join(home, 'account.json'), 'utf8')) as { seed: string };
			const reset = await request.post('/api/delete-everything', {
				data: { code: totp(Buffer.from(seed, 'hex')), variables: true, files: true }
			});
			expect(reset.ok()).toBe(true);

			await squareIcons(page);

			const errors: string[] = [];
			page.on('pageerror', (e) => errors.push(String(e)));
			page.on('console', (m) => {
				// A request the engine answers 404 (a workflow not saved yet) isn't the page's error, nor
				// a message's or an event description's page (a frame's `srcdoc`) refusing to run or
				// load what it holds: that's its sandbox working.
				const sandboxed = /\/api\/(?:mail|calendar-events)\/.+\/page\b|about:srcdoc/.test(`${m.location().url} ${m.text()}`);
				if (m.type() === 'error' && !m.text().startsWith('Failed to load resource') && !sandboxed)
					errors.push(m.text());
				// A derived read after its component went, which keeps its last value for good (B18); a
				// prop changed by a component that doesn't own it; an assignment's value used, which is
				// what was assigned, not the state it became.
				if (m.type() === 'warning' && /derived_inert|ownership_invalid_mutation|assignment_value_stale/.test(m.text()))
					errors.push(m.text());
			});
			await use(errors);
			expect(errors, 'errors in the page').toEqual([]);
		},
		{ auto: true }
	]
});

/** Open the editor and wait until it's running: the page's own `fetch` carries the session's key
    only once the editor has loaded, so a test calling the engine from the page (`page.evaluate`)
    waits for this first. */
export async function openEditor(page: Page): Promise<void> {
	await page.goto('/');
	await expect(page.getByRole('tab', { name: 'Layout' })).toBeVisible({ timeout: 30_000 });
}

/** Open the window on the Layout workspace a new install has: a node editor showing Text Basics
    above an Info editor, waiting for the workflow too: the editor is drawn again once it's
    loaded (`{#key wf}`, NodeEditor.svelte), which closes a header menu opened before then. */
export async function openLayout(page: Page): Promise<void> {
	await page.goto('/');
	await page.getByRole('tab', { name: 'Layout' }).click();
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await expect(header.getByRole('textbox', { name: 'Workflow name' })).toBeVisible();
}

/** Write the layout as the engine keeps it, for the page to load again. A save the window has
    waiting is sent as the page is left (E118), so it's let land first, or the reload would
    write it over this one. */
export async function putLayout(page: Page, request: APIRequestContext, layout: unknown): Promise<void> {
	await page.waitForTimeout(700);
	expect((await request.put('/api/layout', { data: layout })).ok()).toBe(true);
}

/** The Layout workspace with its node editor's area saved as `type`, then reloaded: an editor
    type no longer offered (`retired`, docs/editors/window/editor-types.md), as a layout saved
    before keeps it. */
export async function openSavedAs(page: Page, request: APIRequestContext, type: string): Promise<void> {
	type Tree = { kind: string; type?: string; a?: Tree; b?: Tree };
	await openLayout(page);
	const saved = async () => (await request.get('/api/layout')).json();
	await expect.poll(async () => !!(await saved()).workspaces).toBe(true);
	const layout = await saved();
	const stack: Tree[] = [layout.workspaces.find((w: { name: string }) => w.name === 'Layout').root];
	while (stack.length) {
		const t = stack.pop()!;
		if (t.kind === 'area' && t.type === 'node') { t.type = type; break; }
		if (t.kind === 'split') stack.push(t.b!, t.a!);
	}
	await putLayout(page, request, layout);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).click();
}

/** Pick an item from a header or top-bar menu. A pattern matches items with a shortcut hint,
    whose names end with it ("Undo Add Node Ctrl+Z"). */
export async function menu(page: Page, button: string, item: string | RegExp): Promise<void> {
	await page.getByRole('button', { name: button, exact: true }).click();
	await page.getByRole('menuitem', { name: item, exact: true }).click();
}

/** Make something from File › Add (docs/editors/window/commands.md#top-bar-menus). */
export async function make(page: Page, item: string): Promise<void> {
	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'File', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Add', exact: true }).hover();
	await page.getByRole('menuitem', { name: item, exact: true }).click();
}

/** Wait for the window's history to have a step, named as Edit › Undo names it: the node editor
    pushes one when an edit settles, a moment after it, and the open menu follows (H81). */
export async function undoable(page: Page, step: string): Promise<void> {
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(page.getByRole('menuitem', { name: new RegExp(`^Undo ${step}\\b`) })).toBeVisible();
	await page.keyboard.press('Escape');
}

/** Point at the node editor's canvas, where its shortcuts go (they follow the pointer). */
export async function overCanvas(page: Page, x = 300, y = 200): Promise<void> {
	const box = await page.locator('.svelte-flow__pane').first().boundingBox();
	if (!box) throw new Error('no node editor canvas');
	await page.mouse.move(box.x + x, box.y + y);
}

/** Add a node with Shift+A at the pointer, searching for it by name. */
export async function addNode(page: Page, name: string): Promise<void> {
	await overCanvas(page);
	await page.keyboard.press('Shift+A');
	await page.keyboard.type(name);
	await page.keyboard.press('Enter');
}
