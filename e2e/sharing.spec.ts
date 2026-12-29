/* Export a workflow to a file and import it back (docs/library/sharing/README.md), through the File
   menu and the file dialog; signed and versioned, its signer trusted and a newer one updating it; a
   workspace signed too; an automation shared with what it runs. */

import type { APIRequestContext } from '@playwright/test';
import { expect, menu, openLayout, test } from './fixtures.ts';

/** Changes a workflow here (its nodes moved), so a file's copy of it is another version: a clash,
    not what's here already (docs/library/sharing/importing.md). */
async function change(request: APIRequestContext, id: string) {
	const wf = await (await request.get(`/api/workflows/${id}`)).json();
	for (const n of wf.groups[wf.root].nodes) n.position = [n.position[0] + 40, n.position[1]];
	expect((await request.put(`/api/workflows/${id}`, { data: wf })).ok()).toBe(true);
}

test('exports a workflow and imports it back as a copy', async ({ page, request }) => {
	const names = async () =>
		(await (await request.get('/api/workflows')).json()).map((w: { name: string }) => w.name);

	await openLayout(page);
	await menu(page, 'File', 'Export Workflow…');
	const dialog = page.getByRole('dialog', { name: 'Export “Text Basics”' });
	await expect(dialog.getByRole('textbox', { name: 'File name' })).toHaveValue(
		'Text Basics.jig'
	);
	await dialog.getByRole('button', { name: 'Export', exact: true }).click();
	await expect(dialog).toBeHidden();
	await change(request, 'default-text-basics');

	await menu(page, 'File', 'Import…');
	await page.getByRole('dialog', { name: 'Import' }).getByText('Text Basics.jig', { exact: true }).dblclick();
	const inspect = page.getByRole('dialog', { name: 'Import “Text Basics.jig”' });
	await expect(inspect).toContainText('Already here');
	await inspect.getByRole('button', { name: 'Import', exact: true }).click(); // Keep Both
	await expect.poll(names).toContain('Text Basics.001');
	expect(await names()).toContain('Text Basics');
});

test('a package dropped on the window is sent as it is and imported', async ({ page, request }) => {
	const kept = async () => (await (await request.get('/api/workflows')).json()).length;
	const before = await kept();
	// A package of two workflows, sent as its zip.
	const res = await request.post('/api/export', { data: { workflows: ['default-text-basics', 'default-summarize'], name: 'Kit' } });
	const zip = await res.body();
	expect(res.headers()['content-type']).toBe('application/zip');
	await change(request, 'default-text-basics');

	await openLayout(page);
	await page.evaluate((bytes) => {
		const data = new DataTransfer();
		data.items.add(new File([new Uint8Array(bytes)], 'Kit.jig', { type: 'application/zip' }));
		const target = document.querySelector('.area') ?? document.body;
		for (const type of ['dragenter', 'dragover', 'drop'])
			target.dispatchEvent(new DragEvent(type, { dataTransfer: data, bubbles: true, cancelable: true }));
	}, [...zip]);
	const inspect = page.getByRole('dialog', { name: 'Import “Kit.jig”' });
	await expect(inspect).toContainText('Already here');
	await inspect.getByRole('button', { name: 'Import', exact: true }).click(); // Keep Both
	await expect.poll(kept).toBeGreaterThan(before);
});

test('the Import dialog lists what can act, keeps approvals when ticked and compares fingerprints', async ({ page, request }) => {
	// A workflow that runs a command and gives a model a tool it calls unasked.
	const wf = await (await request.get('/api/workflows/default-text-basics')).json();
	wf.id = 'acting';
	wf.name = 'Acting';
	wf.groups[wf.root].nodes.push(
		{ id: 'cmd', type: 'system.run_command', position: [0, 400], values: { command: 'tidy-up.sh --all' } },
		{ id: 'model', type: 'ai.agent', position: [300, 400], values: { tools: [{ kind: 'node', ref: 'text.hash', approval: 'never' }] } }
	);
	expect((await request.put('/api/workflows/acting', { data: wf })).ok()).toBe(true);
	const res = await request.post('/api/export', { data: { workflows: ['acting'], path: 'Acting.jig' } });
	const { fingerprint } = await res.json();
	expect((await request.delete('/api/workflows/acting')).ok()).toBe(true);

	await openLayout(page);
	await menu(page, 'File', 'Import…');
	await page.getByRole('dialog', { name: 'Import' }).getByText('Acting.jig', { exact: true }).dblclick();
	const inspect = page.getByRole('dialog', { name: 'Import “Acting.jig”' });
	await expect(inspect).toContainText('What can act');
	await expect(inspect).toContainText('Run Command');
	await expect(inspect).toContainText('tidy-up.sh --all');
	await expect(inspect).toContainText('Never Ask: Hash Text');

	// The fingerprint, pasted as people paste it, then one that isn't the file's.
	const field = inspect.getByRole('textbox', { name: 'The fingerprint its sender gave' });
	await field.fill(`sha256: ${fingerprint.toUpperCase()}`);
	await expect(inspect).toContainText("They match: it's the same file");
	await field.fill('0'.repeat(64));
	await expect(inspect).toContainText("They don't match");
	await field.fill('hello');
	await expect(inspect).toContainText("That isn't a fingerprint");

	await inspect.locator('label').filter({ hasText: 'Keep approvals' }).click();
	await expect(inspect.getByRole('checkbox', { name: 'Keep approvals' })).toBeChecked();
	await inspect.getByRole('button', { name: 'Import', exact: true }).click();
	await expect.poll(async () => (await request.get('/api/workflows/acting')).status()).toBe(200);
	const got = await (await request.get('/api/workflows/acting')).json();
	const model = got.groups[got.root].nodes.find((n: { id: string }) => n.id === 'model');
	expect(model.values.tools[0].approval).toBe('never');
	// Recorded for the Imports list under the file's name.
	const imports = (await (await request.get('/api/imports')).json()).imports;
	expect(imports[0].name).toBe('Acting.jig');
});

test('a workflow exported signed and versioned names its signer, is trusted on import, and a newer one updates it (F50e)', async ({ page, request }) => {
	const key = await (await request.post('/api/ssh/keys', { data: { name: 'Mine', type: 'ed25519', comment: '', hosts: [] } })).json();
	const original = await (await request.get('/api/workflows/default-text-basics')).json();

	await openLayout(page);
	await menu(page, 'File', 'Export Workflow…');
	const dialog = page.getByRole('dialog', { name: 'Export “Text Basics”' });
	await dialog.getByRole('combobox', { name: /^Sign With/ }).click();
	await page.getByRole('option', { name: /^Mine/ }).click();
	await dialog.getByRole('textbox', { name: 'Version' }).fill('1.0.0');
	await dialog.getByRole('button', { name: 'Export', exact: true }).click();
	await expect(dialog).toBeHidden();
	expect((await request.delete('/api/workflows/default-text-basics')).ok()).toBe(true);

	await menu(page, 'File', 'Import…');
	await page.getByRole('dialog', { name: 'Import' }).getByText('Text Basics.jig', { exact: true }).dblclick();
	const inspect = page.getByRole('dialog', { name: 'Import “Text Basics.jig”' });
	// Signed with this install's own key: trusted without being added (Q-26c).
	await expect(inspect.getByText('Signed by Mine')).toBeVisible();
	await expect(inspect.getByText('One of your own SSH keys', { exact: false })).toBeVisible();
	await inspect.getByRole('button', { name: 'Import', exact: true }).click();
	await expect.poll(async () => (await request.get('/api/workflows/default-text-basics')).status()).toBe(200);

	// A newer version, of other content, while the copy here is as it arrived.
	await change(request, 'default-text-basics');
	const v2 = { workflows: ['default-text-basics'], path: 'Text Basics 1.1.jig', sign_package_with: key.id, version: '1.1.0' };
	expect((await request.post('/api/export', { data: v2, headers: { 'x-jig-client': 'e2e' } })).ok()).toBe(true);
	expect((await request.put('/api/workflows/default-text-basics', { data: original })).ok()).toBe(true);

	await menu(page, 'File', 'Import…');
	await page.getByRole('dialog', { name: 'Import' }).getByText('Text Basics 1.1.jig', { exact: true }).dblclick();
	const update = page.getByRole('dialog', { name: 'Import “Text Basics 1.1.jig”' });
	await expect(update.getByText('Signed by Mine')).toBeVisible();
	await expect(update.getByText('A newer version of “Text Basics.jig”')).toBeVisible();
	await expect(update.getByText('Replaces 1 thing the earlier import brought that you haven’t changed', { exact: false })).toBeVisible();
	// Update meets nothing to ask about: the earlier import's copy, unchanged, isn't a clash.
	await expect(update.getByText('Already here')).toBeHidden();
	await update.locator('label').filter({ hasText: 'Import Separately' }).click();
	await expect(update.getByText('Already here')).toBeVisible();
	await update.locator('label').filter({ hasText: /^\s*Update\s*$/ }).click();
	await expect(update.getByText('Already here')).toBeHidden();
	await update.getByRole('button', { name: 'Update', exact: true }).click();
	await expect.poll(async () => (await (await request.get('/api/imports')).json()).imports[0]?.package?.version).toBe('1.1.0');
	const imports = (await (await request.get('/api/imports')).json()).imports;
	expect(imports).toHaveLength(1);
	expect(imports[0].updated_from).toBe('1.0.0');
});

test('a workspace exported signed is signed on import, its signer trusted there once its key is gone (F50e)', async ({ page, request }) => {
	const key = await (await request.post('/api/ssh/keys', { data: { name: 'Mine', type: 'ed25519', comment: '', hosts: [] } })).json();

	await openLayout(page);
	await menu(page, 'File', 'Export Workspace…');
	const dialog = page.getByRole('dialog', { name: /^Export “/ });
	await expect(dialog.getByRole('textbox', { name: 'Version' })).toHaveCount(0);
	await dialog.getByRole('combobox', { name: /^Sign With/ }).click();
	await page.getByRole('option', { name: /^Mine/ }).click();
	await dialog.getByRole('textbox', { name: 'File name' }).fill('Space.jig');
	await dialog.getByRole('button', { name: 'Export', exact: true }).click();
	await expect(dialog).toBeHidden();

	// Its key deleted since, it's a key like anyone's, trusted from the dialog.
	expect((await request.delete(`/api/ssh/keys/${key.id}`, { headers: { 'x-jig-client': 'e2e' } })).ok()).toBe(true);
	await menu(page, 'File', 'Import…');
	await page.getByRole('dialog', { name: 'Import' }).getByText('Space.jig', { exact: true }).dblclick();
	const inspect = page.getByRole('dialog', { name: 'Import “Space.jig”' });
	await expect(inspect.getByText('Signed by a key JIG doesn’t trust')).toBeVisible();
	await inspect.getByRole('button', { name: 'Trust Signer…' }).click();
	const card = inspect.getByRole('group', { name: 'Trust signer' });
	await expect(card.getByText(key.fingerprint)).toBeVisible();
	await card.getByRole('textbox', { name: 'Name' }).fill('Me');
	await card.locator('label').filter({ hasText: /checked it with its author/ }).click();
	await card.getByRole('button', { name: 'Trust', exact: true }).click();
	await expect(inspect.getByText('Signed by Me')).toBeVisible();
});

test('Share Assets fills in a chosen asset’s missing details in place (Q-26b)', async ({ page, request }) => {
	expect((await request.post('/api/themes', { data: { name: 'Lending', description: '', author: '', licence: '' } })).ok()).toBe(true);
	await openLayout(page);
	await menu(page, 'File', 'Share Assets…');
	const dialog = page.getByRole('dialog', { name: 'Share Assets' });
	await dialog.getByText('Lending', { exact: true }).click();
	await expect(dialog.getByRole('checkbox', { name: 'Lending', exact: true })).toBeChecked();
	const exporting = dialog.getByRole('button', { name: 'Export…' });
	await expect(exporting).toBeDisabled();
	// Counted as filled only once the engine has saved it: refused, it's still asked for.
	await page.route('**/api/themes/*', (route) => (route.request().method() === 'PATCH' ? route.fulfill({ status: 400, json: { detail: 'Refused for the test' } }) : route.fallback()));
	const refused = dialog.locator('.sd-fill').getByRole('textbox', { name: 'Description', exact: true });
	await refused.fill('Not kept');
	const reread = page.waitForResponse((r) => new URL(r.url()).pathname === '/api/assets');
	await refused.press('Tab');
	await reread;
	await expect(refused).toHaveCount(1);
	await expect(exporting).toBeDisabled();
	await page.unroute('**/api/themes/*');
	for (const field of ['Description', 'Author', 'Licence']) {
		const box = dialog.locator('.sd-fill').getByRole('textbox', { name: field, exact: true });
		await box.fill(`${field} of mine`);
		await box.press('Tab');
		await expect(box).toHaveCount(0);
	}
	await expect(exporting).toBeEnabled();
	await expect(dialog.getByText(/Not ready to share/)).toHaveCount(0);
	const theme = async () => {
		const all = (await (await request.get('/api/themes')).json()) as { themes: { name: string; author?: string; licence?: string }[] };
		const t = all.themes.find((x) => x.name === 'Lending');
		return [t?.author, t?.licence];
	};
	await expect.poll(theme).toEqual(['Author of mine', 'Licence of mine']);
});

test('an automation is shared with what it runs, and its import says what it takes', async ({ page, request }) => {
	const body = { name: 'Brief', run: { workflow: 'lib:default-text-basics:root' }, enabled: true, triggers: [{ kind: 'mail_received', accounts: ['acct-1'], subject: 'Invoice' }] };
	const auto = await (await request.post('/api/automations', { data: body })).json();
	await openLayout(page);
	// Share Assets lists it after the assets, needing no details of its own.
	await menu(page, 'File', 'Share Assets…');
	const dialog = page.getByRole('dialog', { name: 'Share Assets' });
	await dialog.getByText('Brief', { exact: true }).click();
	await expect(dialog.getByRole('checkbox', { name: 'Brief', exact: true })).toBeChecked();
	await expect(dialog.getByRole('button', { name: 'Export…' })).toBeEnabled();
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	// Share… from the Automations editor lists its own first, ticked.
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Automations', exact: true }).click();
	await page.locator('tbody tr').filter({ hasText: 'Brief' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Share…' }).click();
	const first = dialog.getByRole('checkbox').first();
	await expect(first).toHaveAccessibleName('Brief');
	await expect(first).toBeChecked();
	await dialog.getByRole('button', { name: 'Cancel' }).click();

	const res = await request.post('/api/export', { data: { kind: 'share', items: [`automation:${auto.id}`], name: 'Brief', path: 'Brief.jig' } });
	expect(res.ok()).toBe(true);
	expect((await request.delete(`/api/automations/${auto.id}`)).ok()).toBe(true);
	await menu(page, 'File', 'Import…');
	await page.getByRole('dialog', { name: 'Import' }).getByText('Brief.jig', { exact: true }).dblclick();
	const inspect = page.getByRole('dialog', { name: 'Import “Brief.jig”' });
	await expect(inspect).toContainText('What it shares');
	await expect(inspect).toContainText('Takes mail in any of your accounts');
	// One reason, and no Keep tick, since it arrives off whatever's kept (QA-6).
	await expect(inspect).toContainText('Arrives off: it reads your mail.');
	await expect(inspect).not.toContainText('even if you keep');
	await expect(inspect.getByRole('checkbox', { name: 'Keep automations and runs when shown' })).toHaveCount(0);
	await inspect.getByRole('button', { name: 'Import', exact: true }).click();
	await expect.poll(async () => (await (await request.get(`/api/automations/${auto.id}`)).json()).enabled ?? null).toBe(false);
});
