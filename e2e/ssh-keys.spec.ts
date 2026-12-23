/* Preferences › Connections › SSH Keys (docs/architecture/ssh-keys/README.md): a key made, its
   public half shown and copied, edited and deleted; a key rotated, the old one shown as Replaced,
   and Install on Host's form refusing a host that isn't one; a host scanned by a stand-in
   ssh-keyscan (on PATH through Preferences' variables, so nothing reaches the network), its key
   ticked and trusted, a changed key warned of, and known_hosts lines pasted and removed. */

import { createHash, generateKeyPairSync } from 'node:crypto';
import { chmodSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { APIRequestContext, Locator, Page } from '@playwright/test';
import { expect, test } from './fixtures.ts';

async function openTab(page: Page) {
	await page.goto('/');
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByRole('tab', { name: 'Connections', exact: true }).click();
	await prefs.getByRole('tab', { name: 'SSH Keys', exact: true }).click();
	return prefs;
}

/** A new public key as known_hosts has it, Ed25519 or ECDSA P-256, and its fingerprint as
    ssh-keygen prints it. */
function hostKey(ecdsa = false): { line: string; fingerprint: string } {
	const part = (b: Buffer) => Buffer.concat([Buffer.from([0, 0, 0, b.length]), b]);
	const spki = (k: ReturnType<typeof generateKeyPairSync>['publicKey']) => k.export({ format: 'der', type: 'spki' });
	const type = ecdsa ? 'ecdsa-sha2-nistp256' : 'ssh-ed25519';
	const blob = ecdsa
		? Buffer.concat([part(Buffer.from(type)), part(Buffer.from('nistp256')), part(spki(generateKeyPairSync('ec', { namedCurve: 'P-256' }).publicKey).subarray(-65))])
		: Buffer.concat([part(Buffer.from(type)), part(spki(generateKeyPairSync('ed25519').publicKey).subarray(-32))]);
	const fingerprint = `SHA256:${createHash('sha256').update(blob).digest('base64').replace(/=+$/, '')}`;
	return { line: `${type} ${blob.toString('base64')}`, fingerprint };
}

/** Preferences scrolled down by the wheel until `target` is drawn, and into view: a long table
    draws its rows a page at a time (E115). */
async function scrollTo(page: Page, target: Locator) {
	const body = page.getByRole('dialog', { name: 'Preferences' }).getByRole('tabpanel').first();
	const box = await body.boundingBox();
	await page.mouse.move((box?.x ?? 0) + (box?.width ?? 0) / 2, (box?.y ?? 0) + (box?.height ?? 0) / 2);
	await expect(async () => {
		await page.mouse.wheel(0, 2000);
		await expect(target).toBeAttached({ timeout: 200 });
	}).toPass();
	await target.scrollIntoViewIfNeeded();
	await expect(target).toBeVisible();
}

const keys = async (request: APIRequestContext) => (await (await request.get('/api/ssh/keys')).json()).keys;
const hosts = async (request: APIRequestContext) => (await (await request.get('/api/ssh/hosts')).json()).hosts;

test('An SSH key is made, its public key copied, edited and deleted (F48d)', async ({ page, request }) => {
	await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
	const prefs = await openTab(page);
	await expect(prefs.getByText('No SSH keys yet.')).toBeVisible();
	await expect(prefs.getByRole('group', { name: 'SSH agent' })).toBeVisible();

	await prefs.getByRole('button', { name: 'New Key…' }).click();
	const card = prefs.getByRole('group', { name: 'New key' });
	await card.getByRole('textbox', { name: 'Name' }).fill('Deploy');
	await card.getByRole('textbox', { name: 'Hosts' }).fill('github.com');
	await card.getByRole('textbox', { name: 'Hosts' }).press('Enter');
	await card.getByRole('button', { name: 'Make Key' }).click();

	// Its public half shown at once, ready to copy, as the engine gives it.
	await expect(prefs.getByText('Kept “Deploy”')).toBeVisible();
	const [made] = await keys(request);
	expect(made.hosts).toEqual(['github.com']);
	await expect(prefs.getByText(made.public_key)).toBeVisible();
	await prefs.getByRole('button', { name: 'Copy', exact: true }).click();
	await expect.poll(() => page.evaluate(() => navigator.clipboard.readText())).toBe(made.public_key);

	const line = prefs.getByRole('group', { name: 'Deploy' });
	await expect(line.getByText('Ed25519')).toBeVisible();
	await expect(line.getByText('github.com')).toBeVisible();
	await line.getByRole('button', { name: 'Copy Public Key of Deploy' }).click();
	await expect(page.getByText('Copied the public key of “Deploy”')).toBeVisible();

	// Edited: its name, its hosts cleared (any host), and Rotate After kept for F48e.
	await line.getByRole('button', { name: 'Edit Deploy' }).click();
	await line.getByRole('textbox', { name: 'Name' }).fill('Deploy key');
	await line.getByRole('button', { name: 'Remove github.com' }).click();
	await line.getByRole('slider', { name: 'Rotate after (days)' }).focus();
	await page.keyboard.press('Enter');
	await line.getByRole('textbox', { name: 'Rotate after (days)' }).fill('90');
	await page.keyboard.press('Enter');
	await line.getByRole('button', { name: 'Save' }).click();
	const edited = prefs.getByRole('group', { name: 'Deploy key' });
	await expect(edited.getByText('Any host')).toBeVisible();
	expect((await keys(request))[0]).toMatchObject({ name: 'Deploy key', hosts: [], rotate_after: 90 });

	await edited.getByRole('button', { name: 'Delete Deploy key' }).click();
	const confirm = page.getByRole('dialog', { name: 'Delete “Deploy key”?' });
	await expect(confirm.getByText('stop accepting it')).toBeVisible();
	await confirm.getByRole('button', { name: 'Delete', exact: true }).click();
	await expect(prefs.getByText('No SSH keys yet.')).toBeVisible();
	expect(await keys(request)).toEqual([]);
});

test('A key is rotated, the old one kept as Replaced, and Install on Host checks its host (F48e)', async ({ page, request }) => {
	const made = await (await request.post('/api/ssh/keys', { data: { name: 'Deploy', hosts: ['git.example.org'], rotate_after: 90 } })).json();
	const prefs = await openTab(page);
	const line = prefs.getByRole('group', { name: 'Deploy' });
	await line.getByRole('button', { name: 'Rotate Deploy' }).click();
	const confirm = page.getByRole('dialog', { name: 'Rotate “Deploy”?' });
	await expect(confirm.getByText('marked Replaced and still lent')).toBeVisible();
	await confirm.getByRole('button', { name: 'Rotate', exact: true }).click();
	await expect(page.getByText('Rotated “Deploy”')).toBeVisible();

	// The old key stays, Replaced, and can't be rotated again; the new one takes its name and hosts.
	const old = prefs.getByRole('group', { name: 'Deploy' }).filter({ hasText: 'Replaced' });
	await expect(old).toHaveCount(1);
	await expect(old.getByRole('button', { name: 'Rotate Deploy' })).toBeDisabled();
	const listed = await keys(request);
	const fresh = listed.find((k: { state: string }) => k.state === 'active');
	expect(listed.find((k: { id: string }) => k.id === made.id)).toMatchObject({ state: 'replaced', replaced_by: fresh.id });
	expect(fresh).toMatchObject({ name: 'Deploy', hosts: ['git.example.org'], rotate_after: 90 });

	// Install on Host signs in with the key it replaced, and a host that isn't one is refused.
	const now = prefs.getByRole('group', { name: 'Deploy' }).filter({ has: page.getByRole('button', { name: 'Rotate Deploy', disabled: false }) });
	await now.getByRole('button', { name: 'Install Deploy on Host' }).click();
	const form = now.getByRole('group', { name: 'Install on host' });
	await expect(form.getByRole('combobox', { name: 'Sign in with' })).toContainText('Deploy');
	await form.getByRole('textbox', { name: 'Host' }).fill('not a host');
	await form.getByRole('textbox', { name: 'User' }).fill('deploy');
	await form.getByRole('button', { name: 'Install', exact: true }).click();
	await expect(form.getByText("isn't a host's name")).toBeVisible();
	await form.getByRole('button', { name: 'Cancel' }).click();
	await expect(form).toBeHidden();
});

test('A host is scanned and trusted by its ticked key, a changed key warned of, and lines pasted and removed (F48d)', async ({ page, request }) => {
	// The stand-in ssh-keyscan answers with the key in `offered` for the host it's asked for.
	const bin = mkdtempSync(join(tmpdir(), 'jig-keyscan-'));
	try {
		writeFileSync(join(bin, 'ssh-keyscan'), `#!/bin/sh\nfor a; do host="$a"; done\nsed "s/^/$host /" "${join(bin, 'offered')}"\n`);
		chmodSync(join(bin, 'ssh-keyscan'), 0o755);
		const first = hostKey();
		writeFileSync(join(bin, 'offered'), `${first.line}\n`);
		await request.put('/api/environment/PATH', { data: { value: `${bin}:${process.env.PATH}` } });

		const prefs = await openTab(page);
		await expect(prefs.getByText('No known hosts yet.')).toBeVisible();
		await prefs.getByRole('button', { name: 'Add Host…' }).click();
		const card = prefs.getByRole('group', { name: 'Add host' });
		// Host's and Port's labels side by side, on one line (F48e).
		const tops = await Promise.all(['Host', 'Port'].map(async (name) => (await card.getByText(name, { exact: true }).boundingBox())?.y));
		expect(Math.abs((tops[0] ?? 0) - (tops[1] ?? 99))).toBeLessThan(1);
		await card.getByRole('textbox', { name: 'Host' }).fill('git.example.org');
		await card.getByRole('button', { name: 'Scan' }).click();
		const offered = card.getByRole('list', { name: 'Keys offered' });
		await expect(offered.getByText(first.fingerprint)).toBeVisible();
		await expect(offered.getByText('New', { exact: true })).toBeVisible();
		await expect(card.getByRole('button', { name: 'Add', exact: true })).toBeDisabled();
		await offered.getByRole('listitem').filter({ hasText: first.fingerprint }).locator('label').click();
		await expect(offered.getByRole('checkbox', { name: `Trust ${first.fingerprint}` })).toBeChecked();
		await card.getByRole('button', { name: 'Add', exact: true }).click();
		await expect(card).toBeHidden();
		await expect(prefs.getByRole('cell', { name: 'git.example.org', exact: true })).toBeVisible();
		expect((await hosts(request)).map((h: { fingerprint: string }) => h.fingerprint)).toEqual([first.fingerprint]);

		// The host's key changes: the scan warns of it, and nothing new can be ticked.
		writeFileSync(join(bin, 'offered'), `${hostKey().line}\n`);
		await prefs.getByRole('button', { name: 'Add Host…' }).click();
		await card.getByRole('textbox', { name: 'Host' }).fill('git.example.org');
		await card.getByRole('button', { name: 'Scan' }).click();
		await expect(card.getByText('git.example.org has changed its key')).toBeVisible();
		await expect(offered.getByText('Changed', { exact: true })).toBeVisible();
		await card.getByRole('button', { name: 'Cancel' }).click();

		// Lines pasted: a different key for a host kept is refused with the warning.
		const [a, b, c] = [hostKey(), hostKey(true), hostKey()];
		await prefs.getByRole('button', { name: 'Paste Lines…' }).click();
		const paste = prefs.getByRole('group', { name: 'Paste lines' });
		const lines = paste.getByRole('textbox', { name: 'known_hosts lines' });
		await lines.fill(`other.example.org ${c.line}\ngit.example.org ${a.line}`);
		await paste.getByRole('button', { name: 'Import' }).click();
		await expect(paste.getByText('The host key has changed')).toBeVisible();
		expect(await hosts(request)).toHaveLength(1);

		// Two keys for a host on another port and one for another host: each removed alone, or the
		// host's together.
		await lines.fill(`[build.example.org]:2200 ${a.line}\n[build.example.org]:2200 ${b.line}\nother.example.org ${c.line}`);
		await paste.getByRole('button', { name: 'Import' }).click();
		await expect(paste).toBeHidden();
		await expect(prefs.getByRole('cell', { name: '2200', exact: true }).first()).toBeVisible();
		expect(await hosts(request)).toHaveLength(4);

		await prefs.getByRole('button', { name: 'Remove Ed25519 key of other.example.org' }).click();
		await expect(prefs.getByRole('cell', { name: 'other.example.org', exact: true })).toBeHidden();
		await prefs.getByRole('button', { name: 'Remove all keys of [build.example.org]:2200' }).click();
		await expect(prefs.getByRole('cell', { name: 'build.example.org', exact: true })).toHaveCount(0);
		await prefs.getByRole('button', { name: 'Remove Ed25519 key of git.example.org' }).click();
		await expect(prefs.getByText('No known hosts yet.')).toBeVisible();
		expect(await hosts(request)).toEqual([]);
	} finally {
		rmSync(bin, { recursive: true, force: true });
	}
});

const signers = async (request: APIRequestContext) => (await (await request.get('/api/ssh/signers')).json()).signers;

test('A signer is trusted by its public line and its owner\'s fingerprint, a wrong one refused, and removed (F50e)', async ({ page, request }) => {
	const prefs = await openTab(page);
	const section = prefs.locator('[data-pref$="/trusted-signers"]');
	await expect(section.getByText('No trusted signers yet.')).toBeVisible();
	const ada = hostKey();
	await section.getByRole('button', { name: 'Add Signer…' }).click();
	const card = section.getByRole('group', { name: 'Trust signer' });
	await expect(card.getByRole('button', { name: 'Trust', exact: true })).toBeDisabled();
	await card.getByRole('textbox', { name: 'Public key' }).fill(`${ada.line} ada@example.org`);
	await card.getByRole('textbox', { name: 'Fingerprint' }).fill(hostKey().fingerprint);
	await card.getByRole('button', { name: 'Trust', exact: true }).click();
	await expect(card.getByText(/not the .* you confirmed: nothing was trusted/)).toBeVisible();
	expect(await signers(request)).toEqual([]);

	await card.getByRole('textbox', { name: 'Fingerprint' }).fill(ada.fingerprint);
	await card.getByRole('textbox', { name: 'Name' }).fill('Ada Lovelace');
	await card.getByRole('button', { name: 'Trust', exact: true }).click();
	await expect(card).toBeHidden();
	await expect(section.getByRole('cell', { name: 'Ada Lovelace', exact: true })).toBeVisible();
	expect((await signers(request)).map((s: { fingerprint: string }) => s.fingerprint)).toEqual([ada.fingerprint]);

	// Trusting has no node and needs the editor's confirmation: a request without it is refused.
	const other = hostKey();
	const refused = await request.post('/api/ssh/signers', { data: { public_key: other.line, fingerprint: other.fingerprint } });
	expect(refused.status()).toBe(400);

	// Two hundred, added as the editor adds them, drawn at once.
	const many = Array.from({ length: 200 }, () => hostKey());
	for (const [i, k] of many.entries())
		expect((await request.post('/api/ssh/signers', { data: { public_key: k.line, fingerprint: k.fingerprint, name: `Signer ${String(i).padStart(3, '0')}`, confirm: true }, headers: { 'x-jig-client': 'e2e' } })).ok()).toBe(true);
	const start = Date.now();
	await expect(section.getByRole('cell', { name: 'Signer 000', exact: true })).toBeVisible();
	console.log(`201 trusted signers drawn ${Date.now() - start} ms after the last was added`);
	// Past 150, a page at a time as they're scrolled to (E115).
	await scrollTo(page, section.getByRole('cell', { name: 'Signer 199', exact: true }));

	await section.getByRole('button', { name: 'Stop trusting Ada Lovelace' }).click();
	await expect(section.getByRole('cell', { name: 'Ada Lovelace', exact: true })).toBeHidden();
	expect(await signers(request)).toHaveLength(200);
});

test('300 known hosts are drawn a page at a time, the last reached by scrolling and by searching (E115)', async ({ page, request }) => {
	const name = (i: number) => `host-${String(i).padStart(3, '0')}.example.org`;
	const lines = Array.from({ length: 300 }, (_, i) => `${name(i)} ${hostKey().line}`);
	expect((await request.post('/api/ssh/hosts/import', { data: { text: lines.join('\n') } })).ok()).toBe(true);
	const prefs = await openTab(page);
	const section = prefs.locator('[data-pref$="/known-hosts"]');
	const last = section.getByRole('cell', { name: name(299), exact: true });
	await expect(section.getByRole('cell', { name: name(0), exact: true })).toBeVisible();
	// Fewer rows than there are hosts, and the last one not among them until scrolled to.
	expect(await section.getByRole('row').count()).toBeLessThan(150);
	await expect(last).toHaveCount(0);
	await scrollTo(page, last);

	// Searched for from the page opened again, it's the one row shown.
	await openTab(page);
	await prefs.getByRole('searchbox', { name: 'Search Preferences' }).fill(name(299));
	await expect(last).toBeVisible();
	await expect(section.getByRole('row')).toHaveCount(2);
	// Matched by its title, no row matching, it shows them all, a page at a time.
	await prefs.getByRole('searchbox', { name: 'Search Preferences' }).fill('known hosts');
	await expect(section.getByRole('cell', { name: name(0), exact: true })).toBeVisible();
	await expect(last).toHaveCount(0);
});
