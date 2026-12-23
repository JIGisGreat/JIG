/* Preferences › System › Runtimes (docs/ai/models/runtime.md#installed-from-preferences): an
   installed runtime is one line, with Check for Updates and Remove. */

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, openLayout, test } from './fixtures.ts';

test('an installed runtime is one line: its build, the day, Check for Updates and Remove (921c)', async ({ page, request }) => {
	// Installed by hand, as an install leaves it: the build's runtime.json beside its llama-server,
	// and its converter (without which Update is offered, F47).
	const { paths } = await (await request.get('/api/health')).json();
	const folder = join(paths.data, 'runtimes', 'llama.cpp');
	mkdirSync(join(folder, 'convert'), { recursive: true });
	writeFileSync(join(folder, 'llama-server'), '');
	writeFileSync(join(folder, 'convert', 'convert_hf_to_gguf.py'), '');
	const info = { build: 'b12445', variant: 'cpu', label: 'CPU', installed: '2026-10-27T12:00:00+00:00', size: 31_000_000 };
	writeFileSync(join(folder, 'runtime.json'), JSON.stringify(info));

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'System', exact: true }).click();
	await page.getByRole('tablist', { name: 'System tabs' }).getByRole('tab', { name: 'Runtimes', exact: true }).click();
	const llama = page.getByRole('group', { name: 'llama.cpp', exact: true });
	const installed = page.getByRole('status', { name: 'llama.cpp installed' });
	await expect(installed).toContainText('CPU, b12445, 29.6 MB');
	await expect(installed).toContainText(/Installed Oct 2\d, 2026/);
	await expect(llama.getByRole('button', { name: 'Install', exact: true })).toHaveCount(0);
	await installed.getByRole('button', { name: 'Check for Updates' }).click();
	await expect(page.getByText(/^llama\.cpp is up to date: b12445/)).toBeVisible();
	await installed.getByRole('button', { name: 'Remove llama.cpp' }).click();
	await expect(installed).toHaveCount(0);
	await expect(llama.getByRole('button', { name: 'Install', exact: true })).toBeVisible();
});
