/* Widgets in a chat's messages (F22, docs/editors/chat/widgets.md): drawn under the reply, their
   data sources run through the chat, answering the agent, kept as the user's, and a long chat of them drawn as its
   messages are. */

import { expect, openLayout, test } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

const WIDGET = {
	name: 'Order',
	sources: [{ id: 's', name: 'Data', workflow: 'lib:default-text-basics:root', update: 'manual' }],
	components: [
		{ id: 't', type: 'text', props: { text: { kind: 'static', value: 'Pick a size' } } },
		{ id: 'b', type: 'button', on: { press: { run: ['s'] } } }
	]
};

async function chatWith(request: APIRequestContext, title: string, n: number, layout: object = WIDGET): Promise<{ id: string; widgets: { widget: string; message: string }[] }> {
	const chat = await (await request.post('/api/chats', { data: { agent: 'assistant', title } })).json();
	const widgets = [];
	for (let i = 0; i < n; i++) {
		await request.post(`/api/chats/${chat.id}/messages`, { data: { role: 'user', content: `Question ${i}` } });
		widgets.push(await (await request.post(`/api/chats/${chat.id}/widgets`, { data: { layout } })).json());
	}
	return { id: chat.id, widgets };
}

async function showChat(page: Page, title: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: new RegExp(title) }).click();
}

test('draws a message’s widget, its button running its data source through the chat', async ({ page, request }) => {
	const chat = await chatWith(request, 'Ordering', 1);
	const runs: string[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/run')) runs.push(new URL(r.url()).pathname);
	});
	await showChat(page, 'Ordering');
	await expect(page.getByText('Pick a size')).toBeVisible();
	await page.getByRole('button', { name: 'Run', exact: true }).click();
	const { widget, message } = chat.widgets[0];
	await expect.poll(() => runs).toEqual([`/api/chats/${chat.id}/messages/${message}/widgets/${widget}/sources/s/run`]);
	// Its run is the chat's widget's, not a reply.
	await expect(page.getByText(/replied in/)).toHaveCount(0);
});

test('a press waits while a field its data source reads is Required and empty, saying so', async ({ page, request }) => {
	const form = {
		...WIDGET,
		sources: [{ ...WIDGET.sources[0], inputs: { text: { kind: 'control', component: 'r' } } }],
		components: [{ id: 'r', type: 'textfield', props: { required: { kind: 'static', value: true } } }, ...WIDGET.components]
	};
	await chatWith(request, 'Required', 1, form);
	const runs: string[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/run')) runs.push(r.url());
	});
	await showChat(page, 'Required');
	const wrong = page.locator('.mw').getByRole('alert');
	await expect(wrong).toHaveCount(0);
	await page.getByRole('button', { name: 'Run', exact: true }).click();
	await expect(wrong).toHaveText('Required');
	await page.locator('.mw input').fill('Hello');
	await expect(wrong).toHaveCount(0);
	await page.getByRole('button', { name: 'Run', exact: true }).click();
	await expect.poll(() => runs.length).toBe(1);
});

test('a source the engine keeps for the user says what it runs, and runs when asked', async ({ page, request }) => {
	// The engine's rule (an agent's widget runs by itself only what the agent could unasked) is
	// the engine suite's; here, its answer for a run by itself is that it waits.
	const shownRun = { ...WIDGET, sources: [{ ...WIDGET.sources[0], update: 'load' }], components: [WIDGET.components[0]] };
	await chatWith(request, 'Waiting', 1, shownRun);
	const asked: boolean[] = [];
	await page.route('**/sources/s/run', async (route) => {
		const manual = route.request().postDataJSON().manual as boolean;
		asked.push(manual);
		if (manual) await route.continue();
		else await route.fulfill({ json: { run: null, waits: 'Send Mail' } });
	});
	await showChat(page, 'Waiting');
	const note = page.getByText('Data runs “Send Mail” when you ask.');
	await expect(note).toBeVisible();
	await page.getByRole('button', { name: 'Run', exact: true }).click();
	await expect(note).toHaveCount(0);
	expect(asked).toEqual([false, true]);
});

test('an event the widget marks answers the agent, the widget then showing what was sent', async ({ page, request }) => {
	const form = {
		name: 'Order',
		components: [
			{ id: 'f', type: 'textfield', props: { kind: { kind: 'static', value: 'url' } } },
			{ id: 'b', type: 'button', props: { label: { kind: 'static', value: 'Order it' } } }
		],
		outputs: [{ id: 'o', name: 'Size', value: { kind: 'control', component: 'f' } }],
		events: [{ id: 'e', name: 'Send', component: 'b', event: 'press' }]
	};
	await chatWith(request, 'Answering', 1, form);
	const sent: Record<string, unknown>[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/answer')) sent.push(r.postDataJSON());
	});
	await showChat(page, 'Answering');
	const field = page.locator('.mw input');
	const wrong = page.locator('.mw').getByRole('alert');
	// Its Kind is the input's type, and what's typed is checked: Send waits while it's wrong,
	// saying why under the field, and not before it's touched.
	await expect(field).toHaveAttribute('type', 'url');
	await expect(wrong).toHaveCount(0);
	await field.fill('Large');
	// A field's Change isn't marked, so leaving it sends nothing.
	await field.press('Enter');
	await expect(wrong).toHaveText('A web address, as example.com');
	await page.getByRole('button', { name: 'Order it' }).click();
	await field.fill('example.com/large');
	await expect(wrong).toHaveCount(0);
	await page.getByRole('button', { name: 'Order it' }).click();
	await expect.poll(() => sent.length).toBe(1);
	expect(sent[0]).toMatchObject({ event: 'e', values: { o: 'example.com/large' }, controls: { '': { f: 'example.com/large' } } });
	await expect(page.getByText('Answered “Order”')).toBeVisible();
	await expect(page.getByText('Answered: Send')).toBeVisible();
	// Locked with what was sent, until Edit opens it; Cancel puts back what was sent.
	await expect(field).toHaveValue('example.com/large');
	await expect(page.locator('.mw-body[inert]')).toHaveCount(1);
	await page.locator('.mw').getByRole('button', { name: 'Edit' }).click();
	await expect(page.locator('.mw-body[inert]')).toHaveCount(0);
	await field.fill('Small');
	await page.locator('.mw').getByRole('button', { name: 'Cancel' }).click();
	await expect(field).toHaveValue('example.com/large');
	expect(sent).toHaveLength(1);
});

test('Keep as Widget makes an agent’s widget one of the user’s, an undo step, the chat showing its copy', async ({ page, request }) => {
	await chatWith(request, 'Keeping', 1, { ...WIDGET, name: 'Kept Order' });
	const kept = async () => (await (await request.get('/api/layouts')).json()).layouts.filter((l: { name: string }) => l.name === 'Kept Order').length;
	await showChat(page, 'Keeping');
	const w = page.locator('.mw');
	await expect(w.getByText('Pick a size')).toBeVisible();

	await w.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Keep as Widget' }).click();
	await expect.poll(kept).toBe(1);

	// Kept, the corner's menu says so and offers what follows.
	await w.hover();
	await w.getByRole('button', { name: 'Widget' }).click();
	await expect(page.getByRole('menuitem', { name: 'Keep as Widget' })).toBeDisabled();
	await expect(page.getByRole('menuitem', { name: 'Mark as Asset' })).toBeEnabled();
	await page.keyboard.press('Escape');

	// Undone, it's gone, and can be kept again; the chat still shows its own copy.
	await page.keyboard.press('Control+z');
	await expect.poll(kept).toBe(0);
	await expect(w.getByText('Pick a size')).toBeVisible();
	await w.click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Keep as Widget' })).toBeEnabled();
});

test('a long chat of widgets draws the latest 40, quickly', async ({ page, request }) => {
	await chatWith(request, 'Many widgets', 200);
	const plain = await (await request.post('/api/chats', { data: { agent: 'assistant', title: 'Many words' } })).json();
	for (let i = 0; i < 200; i++) {
		await request.post(`/api/chats/${plain.id}/messages`, { data: { role: 'user', content: `Ask ${i}` } });
		await request.post(`/api/chats/${plain.id}/messages`, { data: { role: 'assistant', content: 'Pick a size' } });
	}
	await showChat(page, 'Many words');
	await expect(page.getByText('Ask 199', { exact: true })).toBeVisible();
	const shown = async (title: string, last: string) => {
		await page.getByRole('button', { name: 'Browse chats' }).click();
		const started = Date.now();
		await page.getByRole('menuitem', { name: new RegExp(title) }).click();
		await expect(page.getByText(last, { exact: true })).toBeVisible();
		await expect(page.getByText('Pick a size')).toHaveCount(20);
		return Date.now() - started;
	};
	const widgets = await shown('Many widgets', 'Question 199');
	const words = await shown('Many words', 'Ask 199');
	console.log(`200 replies shown: with widgets ${widgets} ms, without ${words} ms`);
	// Drawn as many as a chat's messages are, not much slower than text.
	expect(widgets).toBeLessThan(words + 1500);
});
