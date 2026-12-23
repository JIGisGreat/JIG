/* The limits on what goes out (docs/architecture/safeguards/what-goes-out.md): Preferences ›
   Account › Limits, where lowering saves at once, raising asks for the password and a code, and a
   value past a ceiling can't be set; and a run paused at one, asked about with Go On and Stop
   alone. The run's requests go to the suite's own engine, by two names, so its sites-per-run
   limit, lowered to one, is met without reaching anything outside. */

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { APIRequestContext, Page } from '@playwright/test';
import { totp } from '../scripts/scratch-env.mjs';
import { expect, openLayout, test } from './fixtures.ts';

// The suite's engine (playwright.config.ts).
const ENGINE = 8731;

const limits = async (request: APIRequestContext) => ((await (await request.get('/api/account/limits')).json()) as { limits: Record<string, number | boolean> }).limits;

async function openLimits(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Account', exact: true }).click();
	await page.getByRole('tablist', { name: 'Account tabs' }).getByRole('tab', { name: 'Limits', exact: true }).click();
}

async function type(page: Page, name: string, value: string) {
	await page.getByRole('slider', { name }).focus();
	await page.keyboard.press('Enter');
	await page.getByRole('textbox', { name }).fill(value);
	await page.keyboard.press('Enter');
}

test('lowering a limit saves at once, raising one asks for the password and a code, and none passes its ceiling', async ({ page, request }) => {
	await openLimits(page);
	const save = page.getByRole('button', { name: 'Save', exact: true });

	// Lowered: saved with nothing asked.
	await type(page, 'Sites reached', '20');
	await save.click();
	await expect.poll(async () => (await limits(request)).hosts).toBe(20);
	await expect(page.getByRole('dialog')).toHaveCount(0);

	// Past its ceiling, the field keeps to the ceiling, and the engine refuses it whatever sends it.
	await type(page, 'Sites reached', '5000');
	await expect(page.getByRole('slider', { name: 'Sites reached' })).toHaveAttribute('aria-valuenow', '1000');
	const past = await request.put('/api/account/limits', { data: { limits: { hosts: 5000 }, confirm: true }, headers: { 'x-jig-client': 'e2e' } });
	expect(past.status()).toBe(400);

	// Raised: asks for the password and a code first.
	await type(page, 'Sites reached', '100');
	await page.getByRole('button', { name: 'Raise Limits…' }).click();
	const asked = page.getByRole('dialog', { name: 'Raise Limits' });
	await expect(asked).toBeVisible();
	expect((await limits(request)).hosts).toBe(20);
	const { password, seed } = JSON.parse(readFileSync(join(process.env.JIG_E2E_HOME ?? '', 'account.json'), 'utf8')) as { password: string; seed: string };
	await asked.getByLabel('Password', { exact: true }).fill(password);
	await asked.getByLabel('Digit 1 of 6').click();
	await page.keyboard.type(totp(Buffer.from(seed, 'hex'), Date.now() + 30_000));
	await expect(asked).toHaveCount(0);
	await expect.poll(async () => (await limits(request)).hosts).toBe(100);
});

test('a run paused at a limit asks with Go On and Stop alone, and Go On lets it carry on', async ({ page, request }) => {
	// One site a run: the second name for the engine is a second site.
	const lowered = await request.put('/api/account/limits', { data: { limits: { hosts: 1 } }, headers: { 'x-jig-client': 'e2e' } });
	expect(lowered.ok()).toBe(true);
	await openLayout(page);
	const asking = (id: string, host: string) => ({
		id, type: 'web.request', values: { method: 'GET', url: `http://${host}:${ENGINE}/api/health`, fail_on_error: false }
	});
	const workflow = {
		id: 'two-sites', name: 'Two Sites', root: 'root',
		groups: { root: {
			name: 'Two Sites',
			interface: { inputs: [], outputs: [{ id: 'a', name: 'A', type: 'int' }, { id: 'b', name: 'B', type: 'int' }] },
			nodes: [asking('one', '127.0.0.1'), asking('two', 'localhost'), { id: 'out', type: 'core.group_output' }],
			links: [{ id: 'l1', from: ['one', 'status'], to: ['out', 'a'] }, { id: 'l2', from: ['two', 'status'], to: ['out', 'b'] }]
		} }
	};
	const started = (await (await request.post('/api/run', { data: { workflow }, headers: { 'x-jig-client': 'e2e' } })).json()) as { ok: boolean; run: string };
	expect(started.ok).toBe(true);

	await page.getByRole('button', { name: 'System Notifications' }).click();
	const card = page.getByRole('group', { name: 'A paused run' });
	await expect(card).toContainText('paused its run at a limit on what goes out');
	await expect(card.getByRole('button', { name: 'Go On' })).toBeVisible();
	await expect(card.getByRole('button', { name: 'Stop' })).toBeVisible();
	for (const other of ['Allow Once', 'Allow for This Chat', 'Always Allow', 'Deny']) await expect(card.getByRole('button', { name: other })).toHaveCount(0);

	await card.getByRole('button', { name: 'Go On' }).click();
	await expect(card).toHaveCount(0);
	await expect.poll(async () => {
		const runs = ((await (await request.get('/api/queue')).json()).runs ?? []) as { id: string; status: string }[];
		return runs.find((r) => r.id === started.run)?.status;
	}).toBe('succeeded');
});
