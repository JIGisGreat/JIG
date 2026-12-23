/* JIG's models in Preferences › AI (docs/editors/preferences/models.md#models): a card each in a
   panel for its type, its details in a Preferences area's sidebar or in place of the page with Back
   when Preferences is opened on its own, and Add Model on a tab of its own (E82c). */

import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';
import { gguf } from './model-files.ts';

async function preferences(page: Page, category: string, tab?: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: category, exact: true }).click();
	if (tab) await page.getByRole('tablist', { name: `${category} tabs` }).getByRole('tab', { name: tab, exact: true }).click();
}

test("a model uploaded from this computer is a card with what it can do, or that it can't load, deleted from its details once asked (F2g, B93, E82c)", async ({ page }) => {
	await preferences(page, 'AI');
	const models = page.getByRole('group', { name: "JIG's models" });
	await expect(models).toContainText('No models yet.');
	// Added on a tab of its own (E82c), listed on Models.
	const tabs = page.getByRole('tablist', { name: 'AI tabs' });
	await tabs.getByRole('tab', { name: 'Add Model', exact: true }).click();
	const upload = page.getByRole('region', { name: 'File upload' }).locator('input[type=file]');
	await upload.setInputFiles({ name: 'tiny-Q4_K_M.gguf', mimeType: 'application/octet-stream', buffer: gguf('1B') });
	await upload.setInputFiles({ name: 'later-Q4_0.gguf', mimeType: 'application/octet-stream', buffer: gguf('2B', 'nothing-yet') });
	// Something that isn't a model is refused, and says why.
	await upload.setInputFiles({ name: 'notes.gguf', mimeType: 'application/octet-stream', buffer: Buffer.from('not a model') });
	await expect(page.getByText(/^Couldn't upload notes\.gguf: notes\.gguf: It isn't a GGUF file/)).toBeVisible();

	await tabs.getByRole('tab', { name: 'Models', exact: true }).click();
	// In the Text card, a card each.
	const card = models.getByRole('list', { name: 'Text', exact: true }).getByRole('listitem', { name: 'tiny-Q4_K_M' });
	await expect(card).toContainText('1B');
	await expect(card).toContainText('Q4_K_M');
	await expect(card.getByRole('img', { name: 'Chat' })).toBeVisible();
	// Its chat template is given tools, so it can use them.
	await expect(card.getByText('Tools', { exact: true })).toBeVisible();
	await expect(card.getByText('Thinking', { exact: true })).toHaveCount(0);
	await expect(card.getByText("Can't be loaded yet")).toHaveCount(0);

	// One of an architecture JIG's llama.cpp doesn't know says it can't be loaded (B93).
	const later = models.getByRole('listitem', { name: 'later-Q4_0' });
	await expect(later.getByText("Can't be loaded yet")).toBeVisible();

	// A click shows its details in the area's sidebar, where it's deleted: what fits on this
	// machine among them, after its notes and before its settings, as the Agents sidebar says it.
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await models.getByRole('button', { name: 'tiny-Q4_K_M: details' }).click();
	await expect(sidebar.getByText('Fits on This Machine')).toBeVisible();
	const order = await sidebar.locator('.md-sub').allInnerTexts();
	expect(order.slice(-2)).toEqual(['Fits on This Machine', 'Settings']);
	const remove = async (name: string) => {
		await models.getByRole('button', { name: `${name}: details` }).click();
		await expect(sidebar.getByRole('tab', { name: 'Model', exact: true })).toHaveAttribute('aria-selected', 'true');
		await expect(sidebar).toContainText(name);
		await sidebar.getByRole('button', { name: 'Delete', exact: true }).click();
		await page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }).click();
		await expect(models.getByRole('listitem', { name })).toHaveCount(0);
	};
	await remove('later-Q4_0');
	await remove('tiny-Q4_K_M');
	await expect(models).toContainText('No models yet.');
});

/** A safetensors file with only a header: `tensors` by name, each its type and shape. */
function safetensors(tensors: Record<string, [string, number[]]>): Buffer {
	const header: Record<string, unknown> = {};
	for (const [name, [dtype, shape]] of Object.entries(tensors)) header[name] = { dtype, shape, data_offsets: [0, 0] };
	const text = Buffer.from(JSON.stringify(header));
	const n = Buffer.alloc(8);
	n.writeBigUInt64LE(BigInt(text.length));
	return Buffer.concat([n, text, Buffer.alloc(4096)]);
}

test("an image model's file is a card under its kind, its details where it came from and notes, one in the wrong folder said (F2ap, F2aq, F2ay, F2ba, E82c)", async ({ page, request }) => {
	// A LoRA put by hand in the checkpoints' folder.
	const { paths } = await (await request.get('/api/health')).json();
	const lora = { 'diffusion_model.layers.0.attention.to_k.lora_A.weight': ['BF16', [32, 3840]] } as Record<string, [string, number[]]>;
	writeFileSync(join(paths.data, 'models', 'checkpoints', 'style.safetensors'), safetensors(lora));

	await preferences(page, 'AI', 'Add Model');
	await page.getByRole('region', { name: 'File upload' }).locator('input[type=file]').setInputFiles({
		name: 'ae.safetensors',
		mimeType: 'application/octet-stream',
		buffer: safetensors({ 'decoder.conv_in.weight': ['BF16', [512, 16, 3, 3]], 'encoder.conv_in.weight': ['BF16', [128, 3, 3, 3]] })
	});
	await page.getByRole('tablist', { name: 'AI tabs' }).getByRole('tab', { name: 'Models', exact: true }).click();
	const models = page.getByRole('group', { name: "JIG's models" });
	// Into the VAEs' folder, by its header, and in their card.
	const vae = models.getByRole('list', { name: 'VAEs' }).getByRole('listitem', { name: 'vae/ae.safetensors' });
	await expect(vae).toContainText('Flux.1');
	await expect(vae.getByRole('img', { name: 'VAE' })).toBeVisible();
	// With the kind its header says, saying where it should be.
	const misplaced = models.getByRole('list', { name: 'Image LoRAs' }).getByRole('listitem', { name: 'checkpoints/style.safetensors' });
	await expect(misplaced).toContainText('Z-Image');
	await expect(misplaced).toContainText('LoRA: it goes in loras/');

	// Its details, in the sidebar: where it came from with the day (F2ay), and your notes, kept as
	// the field loses focus (F2ba); one with no record has its notes alone.
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await models.getByRole('button', { name: 'vae/ae.safetensors: details' }).click();
	await expect(sidebar).toContainText('Uploaded as ae.safetensors');
	// Uploaded, it has no card: its licence is said not to be known.
	await expect(sidebar.getByRole('group', { name: 'Licence' })).toContainText('Licence not known: check its page');
	await expect(sidebar.getByText(/^on \w/)).toBeVisible();
	await sidebar.getByRole('textbox', { name: 'Notes' }).fill('For Z-Image too.');
	await sidebar.getByRole('textbox', { name: 'Notes' }).blur();
	await expect.poll(async () => {
		const { images } = await (await request.get('/api/store')).json();
		return images.find((f: { name: string }) => f.name === 'vae/ae.safetensors')?.notes;
	}).toBe('For Z-Image too.');
	await models.getByRole('button', { name: 'checkpoints/style.safetensors: details' }).click();
	await expect(sidebar.getByRole('textbox', { name: 'Notes' })).toHaveValue('');
	// Put there by hand: where it came from isn't known.
	await expect(sidebar.getByText(/^on \w/)).toHaveCount(0);
	await expect(sidebar).not.toContainText('Uploaded');

	// A search shows only the cards of the types that match.
	await page.getByRole('searchbox', { name: 'Search Preferences' }).fill('style');
	await expect(models.getByRole('list', { name: 'Image LoRAs' })).toBeVisible();
	await expect(models.getByRole('list', { name: 'VAEs' })).toBeHidden();
	await page.getByRole('searchbox', { name: 'Search Preferences' }).fill('');

	await models.getByRole('button', { name: 'vae/ae.safetensors: details' }).click();
	await sidebar.getByRole('button', { name: 'Delete', exact: true }).click();
	await page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }).click();
	await expect(vae).toHaveCount(0);
	// Delete Everything keeps JIG's models, so the one put by hand goes as the test ends.
	await request.delete(`/api/store/models/${encodeURIComponent('checkpoints/style.safetensors')}`);
});

test("opened on its own, a model's details replace the page, with Back to the models (E82c)", async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	const tabs = prefs.getByRole('tablist', { name: 'AI tabs' });
	await prefs.getByRole('tab', { name: 'AI', exact: true }).click();
	await tabs.getByRole('tab', { name: 'Add Model', exact: true }).click();
	await prefs.getByRole('region', { name: 'File upload' }).locator('input[type=file]').setInputFiles({ name: 'tiny-Q4_K_M.gguf', mimeType: 'application/octet-stream', buffer: gguf('1B') });
	await tabs.getByRole('tab', { name: 'Models', exact: true }).click();
	await prefs.getByRole('button', { name: 'tiny-Q4_K_M: details' }).click();
	// The page is gone for its details, its notes and a chat model's settings among them.
	await expect(prefs.getByRole('group', { name: "JIG's models" })).toBeHidden();
	await expect(prefs.getByRole('textbox', { name: 'Notes' })).toBeVisible();
	await prefs.getByRole('button', { name: 'Back', exact: true }).click();
	await expect(prefs.getByRole('listitem', { name: 'tiny-Q4_K_M' })).toBeVisible();
	await prefs.getByRole('button', { name: 'tiny-Q4_K_M: details' }).click();
	await prefs.getByRole('button', { name: 'Delete', exact: true }).click();
	await page.getByRole('dialog', { name: /^Delete/ }).getByRole('button', { name: 'Delete', exact: true }).click();
	// Deleted, it's back on the models.
	await expect(prefs.getByRole('group', { name: "JIG's models" })).toBeVisible();
	await expect(prefs.getByRole('listitem', { name: 'tiny-Q4_K_M' })).toHaveCount(0);
});

test("in an area too narrow for its sidebar, a model's details replace the page, with Back (E86)", async ({ page }) => {
	await page.setViewportSize({ width: 520, height: 800 });
	await preferences(page, 'AI', 'Add Model');
	await page.getByRole('region', { name: 'File upload' }).locator('input[type=file]').setInputFiles({ name: 'tiny-Q4_K_M.gguf', mimeType: 'application/octet-stream', buffer: gguf('1B') });
	await page.getByRole('tablist', { name: 'AI tabs' }).getByRole('tab', { name: 'Models', exact: true }).click();
	const models = page.getByRole('group', { name: "JIG's models" });
	await models.getByRole('button', { name: 'tiny-Q4_K_M: details' }).click();
	await expect(models).toBeHidden();
	await expect(page.getByRole('textbox', { name: 'Notes' })).toBeVisible();
	await expect(page.getByText('Fits on This Machine')).toBeVisible();
	await page.getByRole('button', { name: 'Back', exact: true }).click();
	await expect(models.getByRole('listitem', { name: 'tiny-Q4_K_M' })).toBeVisible();
	// Wide enough again, they're in the sidebar.
	await page.setViewportSize({ width: 1280, height: 800 });
	await models.getByRole('button', { name: 'tiny-Q4_K_M: details' }).click();
	await expect(page.getByRole('complementary', { name: 'Sidebar' }).getByRole('textbox', { name: 'Notes' })).toBeVisible();
	await expect(models).toBeVisible();
});
