/* An approval's card (docs/ai/tools/approving.md): its arguments whole, bidirectional
 * controls shown as marks rather than obeyed, what a call would read (#asking-before-reading), and
 * what the chat has read from outside and a new place it would send to
 * (docs/architecture/safeguards/untrusted-content.md). What the answers do is the engine's tests'. */

import { expect, openLayout, test } from './fixtures.ts';

test('an approval shows its arguments whole, bidirectional controls as marks, and what it would read (QA-3, QA-4, QA-1)', async ({ page, request }) => {
	const chat = (await (await request.post('/api/chats', { data: { agent: 'assistant', title: 'Asking' } })).json()) as { id: string };
	const long = '# harmless note\n'.repeat(200) + 'rm -rf ~/important';
	await page.route('**/api/approvals', (route) => {
		const at = new Date().toISOString();
		const asked = {
			id: 'q1', run: null, node: 'agent', call: 'c1', chat: chat.id,
			arguments: { file: 'aaaa\u202Etxt.exe', text: long },
			reaches: [{ kind: 'path', path: '/home/someone/.ssh/id_ed25519' }],
			tool: { key: 'node:file.save_text', label: 'Save Text', kind: 'node', side_effects: [] },
			agent: { key: 'agent:assistant', name: 'Assistant' }, source: { kind: 'chat', id: chat.id },
			asked: at, expires: at, can_always: true
		};
		return route.fulfill({ json: { approvals: [asked] } });
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('listbox', { name: 'Chats' }).getByText('Asking', { exact: true }).click();
	const card = page.getByRole('group', { name: 'Approve a tool call' });
	await expect(card.getByText('/home/someone/.ssh/id_ed25519')).toBeVisible();
	await expect(card.getByText(/outside the files folder/)).toBeVisible();
	// The override is a mark in its place, so the name reads as stored: …txt.exe, not …exe.txt.
	await expect(card.getByRole('img', { name: 'Control character U+202E' })).toBeVisible();
	await expect(card.getByText('txt.exe')).toBeVisible();
	// Every line of the long text is there, the last one too, scrolled to.
	const last = card.getByText(/rm -rf ~\/important/);
	await last.scrollIntoViewIfNeeded();
	await expect(last).toBeVisible();
});

test('an approval says what the chat has read from outside and a new place it would send to, without Always Allow', async ({ page, request }) => {
	const chat = (await (await request.post('/api/chats', { data: { agent: 'assistant', title: 'Read Outside' } })).json()) as { id: string };
	await page.route('**/api/approvals', (route) => {
		const at = new Date().toISOString();
		const asked = {
			id: 'q2', run: null, node: 'agent', call: 'c1', chat: chat.id,
			arguments: { method: 'POST', url: 'https://hooks.example.net/a' },
			reaches: [],
			read: [
				{ kind: 'page', url: 'https://example.com/planted' },
				{ kind: 'mail', from: 'eve@example.com', subject: 'Urgent' }
			],
			sends: [{ kind: 'host', host: 'hooks.example.net' }],
			tool: { key: 'node:web.request', label: 'HTTP Request', kind: 'node', side_effects: [] },
			agent: { key: 'agent:assistant', name: 'Assistant' }, source: { kind: 'chat', id: chat.id },
			asked: at, expires: at, can_always: false
		};
		return route.fulfill({ json: { approvals: [asked] } });
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('listbox', { name: 'Chats' }).getByText('Read Outside', { exact: true }).click();
	const card = page.getByRole('group', { name: 'Approve a tool call' });
	await expect(card.getByText(/read this from outside JIG/)).toBeVisible();
	await expect(card.getByText('https://example.com/planted')).toBeVisible();
	await expect(card.getByText('eve@example.com')).toBeVisible();
	await expect(card.getByText(/a site it hasn't sent to before/)).toBeVisible();
	await expect(card.getByText('hooks.example.net', { exact: true })).toBeVisible();
	await expect(card.getByRole('button', { name: 'Allow Once' })).toBeVisible();
	await expect(card.getByRole('button', { name: 'Always Allow' })).toHaveCount(0);
	// Each line is cut short with the whole in its tooltip.
	await expect(card.locator('[data-tooltip="Mail from eve@example.com: Urgent"]')).toBeVisible();
	await expect(card.locator('[data-tooltip="Sends to hooks.example.net, a site it hasn\'t sent to before"]')).toBeVisible();
});

test('a picture that may show a real person asks for consent with the picture, Go On and Stop alone', async ({ page, request }) => {
	const chat = (await (await request.post('/api/chats', { data: { agent: 'assistant', title: 'Likeness' } })).json()) as { id: string };
	await page.route('**/api/approvals', (route) => {
		const at = new Date().toISOString();
		const asked = {
			id: 'q3', run: null, node: 'empty', call: 'c1', chat: chat.id, arguments: {}, reaches: [],
			tool: { key: 'consent:likeness', label: 'Empty Video Latent', kind: 'consent', side_effects: [] },
			consent: { use: 'start', picture: 'image:0123456789abcdef' },
			agent: { key: 'agent:assistant', name: 'Assistant' }, source: { kind: 'chat', id: chat.id },
			asked: at, expires: at, can_always: false
		};
		return route.fulfill({ json: { approvals: [asked] } });
	});
	const answered: string[] = [];
	await page.route('**/api/approvals/q3', (route) => {
		answered.push((route.request().postDataJSON() as { answer: string }).answer);
		return route.fulfill({ json: { ok: true } });
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('listbox', { name: 'Chats' }).getByText('Likeness', { exact: true }).click();
	const card = page.getByRole('group', { name: 'Consent for a picture' });
	await expect(card).toContainText('uses a picture that may show a real person');
	// The picture asked about, a file's too, as the engine keeps it to be shown.
	await expect(card.getByRole('img', { name: 'The picture' })).toBeVisible();
	for (const other of ['Allow Once', 'Allow for This Chat', 'Always Allow', 'Deny']) await expect(card.getByRole('button', { name: other })).toHaveCount(0);
	await expect(card.getByRole('button', { name: 'Stop' })).toBeVisible();
	await card.getByRole('button', { name: 'Go On' }).click();
	await expect.poll(() => answered).toEqual(['once']);
});
