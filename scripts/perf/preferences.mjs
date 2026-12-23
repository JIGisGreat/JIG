/* Preferences' long lists (E115): 300 known hosts in a table, 300 image LoRAs as cards, and
   searching Preferences with them there. */

import { generateKeyPairSync } from 'node:crypto';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { engineCall as call } from '../scratch-env.mjs';
import { act, fps, frames } from './timing.mjs';

/** A safetensors file with only a header: a LoRA, as the image models' folder reads one. */
function lora() {
	const header = { 'diffusion_model.layers.0.attention.to_k.lora_A.weight': { dtype: 'BF16', shape: [32, 3840], data_offsets: [0, 0] } };
	const text = Buffer.from(JSON.stringify(header));
	const n = Buffer.alloc(8);
	n.writeBigUInt64LE(BigInt(text.length));
	return Buffer.concat([n, text, Buffer.alloc(4096)]);
}

/** A known_hosts line for `host`, with a new Ed25519 key. */
function hostLine(host) {
	const part = (b) => Buffer.concat([Buffer.from([0, 0, 0, b.length]), b]);
	const key = generateKeyPairSync('ed25519').publicKey.export({ format: 'der', type: 'spki' }).subarray(-32);
	const blob = Buffer.concat([part(Buffer.from('ssh-ed25519')), part(key)]);
	return `${host} ssh-ed25519 ${blob.toString('base64')}`;
}

/** 300 known hosts, host-000.example.org to host-299, and 300 LoRA files in the models folder. */
export async function prefsSeed(engine) {
	const lines = Array.from({ length: 300 }, (_, i) => hostLine(`host-${String(i).padStart(3, '0')}.example.org`));
	await call(engine, 'POST', '/api/ssh/hosts/import', { text: lines.join('\n') });
	const { paths } = await call(engine, 'GET', '/api/health');
	const dir = join(paths.data, 'models', 'loras');
	mkdirSync(dir, { recursive: true });
	const file = lora();
	for (let i = 0; i < 300; i++) writeFileSync(join(dir, `style-${String(i).padStart(3, '0')}.safetensors`), file);
	return '300 known hosts, 300 LoRA files';
}

/** Scroll Preferences' body to its end, a step at a time. */
async function scrollDown(page, steps = 40) {
	const body = page.locator('.pe-body').first();
	const box = await body.boundingBox();
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	for (let i = 0; i < steps; i++) {
		await page.mouse.wheel(0, 400);
		await frames(page);
	}
}

export async function preferences({ page }) {
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	await prefs.waitFor();
	const rows = () => prefs.locator('tr').count();
	const cards = () => prefs.locator('[role="listitem"]').count();
	await act(page, 'Connections (300 known hosts)', async () => {
		await prefs.getByRole('tab', { name: 'Connections', exact: true }).click();
		await prefs.getByRole('tab', { name: 'SSH Keys', exact: true }).click();
		await prefs.getByRole('cell', { name: 'host-000.example.org', exact: true }).waitFor();
	});
	console.log(`  rows drawn: ${await rows()}`);
	await fps(page, 'scroll Known Hosts to its end', () => scrollDown(page));
	console.log(`  rows drawn: ${await rows()}`);
	await act(page, 'AI › Models (300 LoRAs)', async () => {
		await prefs.getByRole('tab', { name: 'AI', exact: true }).click();
		await prefs.getByRole('tablist', { name: 'AI tabs' }).getByRole('tab', { name: 'Models', exact: true }).click();
		await prefs.getByRole('listitem', { name: 'loras/style-000.safetensors' }).waitFor();
	});
	console.log(`  cards drawn: ${await cards()}`);
	await fps(page, 'scroll the models to their end', () => scrollDown(page));
	const search = prefs.getByRole('searchbox', { name: 'Search Preferences' });
	await act(page, 'search “example” (every host)', async () => {
		await search.fill('example');
		await prefs.getByRole('cell', { name: 'host-000.example.org', exact: true }).waitFor();
	});
	console.log(`  rows drawn: ${await rows()}`);
	await act(page, 'search “host-299”', async () => {
		await search.fill('host-299');
		await prefs.getByRole('cell', { name: 'host-299.example.org', exact: true }).waitFor();
	});
	await act(page, 'search “lora” (every LoRA)', async () => {
		await search.fill('lora');
		await prefs.getByRole('listitem', { name: 'loras/style-000.safetensors' }).waitFor();
	});
	console.log(`  cards drawn: ${await cards()}`);
	await act(page, 'search cleared', () => search.fill(''));
	await page.keyboard.press('Escape');
}
