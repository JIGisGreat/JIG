/* The window's sounds (docs/editors/window/tray.md#sounds): Preferences › Interface › Sounds' pack
   and Play, a run finishing heard, Do Not Disturb silencing the events, Mute and the volumes in the
   tray's speaker and Preferences; the
   interactions' sounds, off until turned on, deleting, undoing, dragging and linking among them;
   and Play Sound and Notify's Sound. Each sound played is counted by spying on Web Audio's
   sources, and named by the file its buffer was decoded from. */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, menu, openLayout, test, undoable } from './fixtures.ts';

const played = (page: Page) => page.evaluate(() => (window as unknown as { played: number }).played);
const sounds = async (request: APIRequestContext) => (await (await request.get('/api/layout')).json()).interface?.sounds;

const DONE = ['succeeded', 'failed', 'cancelled'];
const waiting = async (request: APIRequestContext) => ((await (await request.get('/api/queue')).json()).runs as { status: string }[]).filter((r) => !DONE.includes(r.status)).length;

/** Wait for the window to have been told a run ended, not only for the engine's queue to say so:
    it pushes the queue a moment after (`QUEUE_PUSH_INTERVAL`), so a setting changed in between
    would be what the window hears the end under. `runs` is how many of Text Basics have been
    started; the queue holds others (a default's run at start-up). */
function trackQueue(page: Page) {
	let last = '';
	page.on('websocket', (ws) =>
		ws.on('framereceived', (f) => {
			if (typeof f.payload === 'string' && /"type": ?"queue"/.test(f.payload)) last = f.payload;
		})
	);
	return async (runs: number) => {
		await expect
			.poll(() => {
				try {
					const r = ((JSON.parse(last).runs ?? []) as { status: string; workflow: { id: string } }[]).filter((x) => x.workflow.id === 'default-text-basics');
					return r.length >= runs && r.every((x) => DONE.includes(x.status));
				} catch {
					return false;
				}
			})
			.toBe(true);
		await page.evaluate(() => new Promise((done) => setTimeout(done, 0)));
	};
}

async function runBasics(request: APIRequestContext) {
	const basics = await (await request.get('/api/workflows/default-text-basics')).json();
	expect((await request.post('/api/run', { data: { workflow: basics } })).ok()).toBe(true);
}

test('a pack is picked and heard, a run finishing plays, Do Not Disturb silences it, and the tray mutes', async ({ page, request }) => {
	await page.addInitScript(() => {
		const w = window as unknown as { played: number };
		w.played = 0;
		const start = AudioBufferSourceNode.prototype.start;
		AudioBufferSourceNode.prototype.start = function (...args: Parameters<typeof start>) {
			w.played++;
			return start.apply(this, args);
		};
	});
	const told = trackQueue(page);
	await openLayout(page);
	await menu(page, 'Edit', /^Preferences/);
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Sounds', exact: true }).click();

	// Zen: its events' sounds fetched from the window's library as it's chosen, and heard with Play.
	await prefs.getByRole('combobox', { name: 'Pack', exact: true }).click();
	const fetched = page.waitForRequest('**/sounds/zen/notification.mp3');
	await page.getByRole('option', { name: /^Zen/ }).click();
	await fetched;
	await expect.poll(async () => (await sounds(request))?.pack).toBe('zen');
	await prefs.getByRole('button', { name: 'Play', exact: true }).click();
	await expect.poll(() => played(page)).toBe(1);
	await page.keyboard.press('Escape');

	// A run you start finishing is heard; under Do Not Disturb it isn't.
	await runBasics(request);
	await expect.poll(() => played(page)).toBe(2);
	const tray = page.getByRole('button', { name: 'Notifications', exact: true });
	await tray.click();
	const panel = page.locator('.tp');
	await panel.getByText('Do Not Disturb').click();
	await runBasics(request);
	await expect.poll(() => waiting(request)).toBe(0);
	await told(2);
	expect(await played(page)).toBe(2);
	await panel.getByText('Do Not Disturb').click();

	// The tray's speaker mutes every sound, its icon says so, and its volume is every sound's.
	const speaker = page.getByRole('button', { name: 'Volume', exact: true });
	await speaker.click();
	const volumes = page.getByRole('dialog', { name: 'Volume' });
	await volumes.getByRole('button', { name: 'Mute', exact: true }).click();
	await expect.poll(async () => (await sounds(request))?.mute).toBe(true);
	await expect(speaker).toHaveAttribute('data-tooltip', /Sounds are muted/);
	await expect(volumes.getByRole('slider', { name: 'Master Volume' })).toBeDisabled();
	await runBasics(request);
	await expect.poll(() => waiting(request)).toBe(0);
	await told(3);
	expect(await played(page)).toBe(2);
	await volumes.getByRole('button', { name: 'Unmute', exact: true }).click();
	await volumes.getByRole('slider', { name: 'Master Volume' }).fill('40');
	// The events' own volume under it; the interactions' only while they make sounds.
	await volumes.getByRole('slider', { name: 'Events', exact: true }).fill('90');
	await expect(volumes.getByRole('slider', { name: 'Interactions', exact: true })).toHaveCount(0);
	await expect.poll(async () => await sounds(request)).toEqual({ pack: 'zen', volume: 40, event_volume: 90, interaction_volume: 50, mute: false, events: true, off: [], interactions: false, interactions_off: [] });
	// Preferences shows the same, and the interactions' volume once they're on.
	await page.keyboard.press('Escape');
	await menu(page, 'Edit', /^Preferences/);
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Sounds', exact: true }).click();
	await expect(prefs.getByRole('slider', { name: 'Master Volume (%)' })).toHaveAttribute('aria-valuenow', '40');
	await expect(prefs.getByRole('slider', { name: 'Event Volume (%)' })).toHaveAttribute('aria-valuenow', '90');
	await expect(prefs.getByRole('slider', { name: 'Interaction Volume (%)' })).toHaveCount(0);
	await prefs.getByText('Sounds for Interactions', { exact: true }).click();
	await expect(prefs.getByRole('slider', { name: 'Interaction Volume (%)' })).toHaveAttribute('aria-valuenow', '50');
	// Events off hides theirs, here and in the tray.
	await prefs.getByText('Sounds for Events', { exact: true }).click();
	await expect(prefs.getByRole('slider', { name: 'Event Volume (%)' })).toHaveCount(0);
	await page.keyboard.press('Escape');
	await expect(prefs).toHaveCount(0);
	await speaker.click();
	await expect(volumes.getByRole('slider', { name: 'Events', exact: true })).toHaveCount(0);
	await volumes.getByRole('slider', { name: 'Interactions', exact: true }).fill('20');
	await expect.poll(async () => (await sounds(request))?.interaction_volume).toBe(20);
});

/** Name each sound played, by the file its buffer was decoded from, in `window.heard`. */
async function nameSounds(page: Page) {
	await page.addInitScript(() => {
		const w = window as unknown as { heard: string[] };
		w.heard = [];
		const fromUrl = new WeakMap<ArrayBuffer, string>();
		const fromBytes = new WeakMap<AudioBuffer, string>();
		const read = Response.prototype.arrayBuffer;
		Response.prototype.arrayBuffer = async function () {
			const bytes = await read.call(this);
			fromUrl.set(bytes, this.url);
			return bytes;
		};
		const decode = BaseAudioContext.prototype.decodeAudioData;
		BaseAudioContext.prototype.decodeAudioData = async function (bytes: ArrayBuffer) {
			const url = fromUrl.get(bytes) ?? '';
			const b = await decode.call(this, bytes);
			fromBytes.set(b, url.replace(/^.*\/([^/]+)\.mp3$/, '$1'));
			return b;
		};
		const start = AudioBufferSourceNode.prototype.start;
		AudioBufferSourceNode.prototype.start = function (...args: Parameters<typeof start>) {
			w.heard.push((this.buffer && fromBytes.get(this.buffer)) || '?');
			return start.apply(this, args);
		};
	});
}

/** What's been heard, the pointer's hovering aside. */
const heard = async (page: Page) => (await page.evaluate(() => (window as unknown as { heard: string[] }).heard)).filter((s) => s !== 'hover');
const hovered = async (page: Page) => (await page.evaluate(() => (window as unknown as { heard: string[] }).heard)).includes('hover');

test('interactions make no sound until turned on, then presses, switches, dialogs and hovering do', async ({ page, request }) => {
	await nameSounds(page);
	await openLayout(page);
	await menu(page, 'Edit', /^Preferences/);
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Sounds', exact: true }).click();
	expect(await heard(page)).toEqual([]);
	expect(await hovered(page)).toBe(false);

	await prefs.getByText('Sounds for Interactions', { exact: true }).click();
	await expect.poll(async () => (await sounds(request))?.interactions).toBe(true);
	// A press, and Play's own sound after it.
	await prefs.getByRole('button', { name: 'Play', exact: true }).click();
	await expect.poll(() => heard(page)).toEqual(['press', 'notification']);
	// A switch turned off, kept by itself.
	await prefs.getByText('Undo and redo', { exact: true }).click();
	await expect.poll(async () => (await sounds(request))?.interactions_off).toEqual(['undo']);
	await expect.poll(() => heard(page)).toEqual(['press', 'notification', 'toggle-off']);
	// The dialog closing, and the pointer coming onto a control.
	await page.keyboard.press('Escape');
	await expect.poll(async () => (await heard(page)).at(-1)).toBe('close');
	await page.getByRole('button', { name: 'Edit', exact: true }).hover();
	await expect.poll(() => hovered(page)).toBe(true);
	// A menu opening.
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await expect.poll(async () => (await heard(page)).slice(-2)).toEqual(['press', 'open']);
});

/** Open Layout and turn the interactions' sounds on in Preferences, which starts the player too. */
async function interactionsOn(page: Page, request: APIRequestContext) {
	await openLayout(page);
	await menu(page, 'Edit', /^Preferences/);
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Sounds', exact: true }).click();
	await prefs.getByText('Sounds for Interactions', { exact: true }).click();
	await expect.poll(async () => (await sounds(request))?.interactions).toBe(true);
	await page.keyboard.press('Escape');
	await expect(prefs).toHaveCount(0);
}

/** What's been heard of the given sounds, in order, the presses and menus around them aside. */
const heardOf = async (page: Page, ...names: string[]) => (await heard(page)).filter((s) => names.includes(s));

test('deleting one thing or several together, undoing and redoing are heard', async ({ page, request }) => {
	await nameSounds(page);
	for (const name of ['Bulk A', 'Bulk B']) await request.post('/api/automations', { data: { name, enabled: true, triggers: [{ kind: 'startup' }] } });
	const listed = async () => ((await (await request.get('/api/automations')).json()).automations as { name: string }[]).filter((a) => a.name.startsWith('Bulk')).length;
	await interactionsOn(page, request);
	const node = page.locator('.svelte-flow__node[data-id="view"]');
	// One node deleted, in the node editor.
	await node.click();
	await page.keyboard.press('x');
	await expect(node).toHaveCount(0);
	await expect.poll(() => heardOf(page, 'delete', 'undo', 'redo')).toEqual(['delete']);

	// Two automations deleted together: one step, and one sound (52307e6).
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Automations', exact: true }).click();
	const row = (name: string) => page.locator('tbody tr').filter({ hasText: name });
	await row('Bulk A').click();
	await row('Bulk B').click({ modifiers: ['Shift'] });
	await expect(page.locator('tbody tr[aria-selected="true"]')).toHaveCount(2);
	await page.keyboard.press('x');
	await expect.poll(listed).toBe(0);
	await undoable(page, 'Delete Automations');
	await expect.poll(() => heardOf(page, 'delete', 'undo', 'redo')).toEqual(['delete', 'delete']);

	// Undo and redo.
	await page.locator('tbody').hover();
	await page.keyboard.press('Control+z');
	await expect.poll(listed).toBe(2);
	await expect.poll(() => heardOf(page, 'delete', 'undo', 'redo')).toEqual(['delete', 'delete', 'undo']);
	await page.keyboard.press('Control+Shift+z');
	await expect.poll(listed).toBe(0);
	await expect.poll(() => heardOf(page, 'delete', 'undo', 'redo')).toEqual(['delete', 'delete', 'undo', 'redo']);
});

test('a node dragged and put down, and a new link let go on a socket, are heard', async ({ page, request }) => {
	await nameSounds(page);
	await interactionsOn(page, request);
	const centre = async (selector: string) => {
		const box = (await page.locator(selector).boundingBox())!;
		return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
	};
	// Change Case dragged by its header and put down.
	const header = (await page.locator('.svelte-flow__node[data-id="case"]').boundingBox())!;
	await page.mouse.move(header.x + header.width / 2, header.y + 8);
	await page.mouse.down();
	await page.mouse.move(header.x + header.width / 2 + 20, header.y + 18, { steps: 4 });
	await page.mouse.move(header.x + header.width / 2 + 60, header.y + 48, { steps: 6 });
	await page.mouse.up();
	await expect.poll(() => heardOf(page, 'drag-start', 'drop', 'snap')).toEqual(['drag-start', 'drop']);

	// A new link from a String's output let go on Join Strings' Delimiter.
	const edges = page.locator('.svelte-flow__edge');
	await expect(edges).toHaveCount(6);
	const from = await centre('[data-nodeid="c"][data-handleid="out:string"]');
	const to = await centre('[data-nodeid="join"][data-handleid="in:delimiter"]');
	await page.mouse.move(from.x, from.y);
	await page.mouse.down();
	await page.mouse.move(to.x, to.y, { steps: 10 });
	await page.mouse.up();
	await expect(edges).toHaveCount(7);
	await expect.poll(() => heardOf(page, 'drag-start', 'drop', 'snap')).toEqual(['drag-start', 'drop', 'snap']);
});

test('Play Sound and a Notify’s Sound play the sound they name, as Do Not Disturb allows', async ({ page }) => {
	await nameSounds(page);
	const socket = page.waitForEvent('websocket', (ws) => ws.url().includes('/api/events'));
	await openLayout(page);
	const client = new URL((await socket).url()).searchParams.get('client') ?? '';
	const post = (path: string, body: unknown) =>
		page.evaluate(
			async ({ path, body, client }) =>
				(await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json', 'x-jig-client': client }, body: JSON.stringify(body) })).status,
			{ path, body, client }
		);
	const workflow = {
		id: 'play-a-sound',
		name: 'Play a Sound',
		root: 'root',
		groups: {
			root: {
				name: 'Play a Sound',
				interface: { inputs: [], outputs: [{ id: 'r', name: 'Sound', type: 'string' }] },
				nodes: [
					{ id: 's', type: 'system.play_sound', values: { sound: 'level-up' } },
					{ id: 'out', type: 'core.group_output' }
				],
				links: [{ id: 'l', from: ['s', 'sound'], to: ['out', 'r'] }]
			}
		}
	};
	expect(await post('/api/run', { workflow })).toBe(200);
	// The run's finishing is heard too, after it.
	await expect.poll(() => heard(page)).toEqual(expect.arrayContaining(['level-up', 'complete']));

	// A Notify's sound in place of a notification's, and None for none.
	const before = (await heard(page)).length;
	expect(await post('/api/notifications', { title: 'Mentioned', toast_only: true, sound: 'mention' })).toBe(200);
	await expect(page.locator('.toaster-top-right').getByText('Mentioned')).toBeVisible();
	await expect.poll(async () => (await heard(page)).slice(before)).toEqual(['mention']);
	expect(await post('/api/notifications', { title: 'Quietly', sound: 'none' })).toBe(200);
	await expect(page.locator('.toaster-top-right').getByText('Quietly')).toBeVisible();
	expect((await heard(page)).slice(before)).toEqual(['mention']);

	// Do Not Disturb holds a workflow's sound back.
	await page.getByRole('button', { name: 'Notifications', exact: true }).click();
	await page.locator('.tp').getByText('Do Not Disturb').click();
	expect(await post('/api/sounds/play', { sound: 'achievement' })).toBe(200);
	expect(await post('/api/notifications', { title: 'Later', toast_only: true, sound: 'success' })).toBe(200);
	await page.locator('.tp').getByText('Do Not Disturb').click();
	expect(await post('/api/sounds/play', { sound: 'badge' })).toBe(200);
	await expect.poll(async () => (await heard(page)).slice(before)).toEqual(['mention', 'badge']);
});
