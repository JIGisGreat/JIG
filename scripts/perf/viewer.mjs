/* The Image Viewer measurement (F36h): a 4K EXR, opened from the File Browser as a file is, panned
   and zoomed through the view transform, and saved again as an EXR by Save Image's operation. */

import { deflateSync, crc32 } from 'node:zlib';
import { authorization, engineCall as call } from '../scratch-env.mjs';
import { act, fps, frames } from './timing.mjs';
import { switchArea } from './app.mjs';

const FILE = 'Viewer 4K.exr';
const WIDTH = 3840;
const HEIGHT = 2160;

/** A 4K picture of colour ramps, as a PNG. */
function ramps() {
	const row = WIDTH * 3 + 1;
	const rows = Buffer.alloc(row * HEIGHT);
	for (let y = 0; y < HEIGHT; y++) {
		for (let x = 0; x < WIDTH; x++) {
			const at = y * row + 1 + x * 3;
			rows[at] = (x * 255) / WIDTH;
			rows[at + 1] = (y * 255) / HEIGHT;
			rows[at + 2] = ((x + y) * 255) / (WIDTH + HEIGHT);
		}
	}
	const chunk = (type, data) => {
		const head = Buffer.alloc(8);
		head.writeUInt32BE(data.length);
		head.write(type, 4, 'ascii');
		const crc = Buffer.alloc(4);
		crc.writeUInt32BE(crc32(Buffer.concat([head.subarray(4), data])));
		return Buffer.concat([head, data, crc]);
	};
	const ihdr = Buffer.alloc(13);
	ihdr.writeUInt32BE(WIDTH, 0);
	ihdr.writeUInt32BE(HEIGHT, 4);
	ihdr.set([8, 2, 0, 0, 0], 8);
	const signature = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
	return Buffer.concat([signature, chunk('IHDR', ihdr), chunk('IDAT', deflateSync(rows)), chunk('IEND', Buffer.alloc(0))]);
}

/** The 4K picture kept, then saved in the files folder as an EXR, in half floats. */
export async function viewerSeed(engine) {
	const res = await fetch(`${engine}/api/images?name=ramps.png`, {
		method: 'POST',
		headers: { 'content-type': 'image/png', ...authorization(engine) },
		body: ramps()
	});
	if (!res.ok) throw new Error(`The picture's upload: ${res.status} ${await res.text()}`);
	const { ref } = await res.json();
	await call(engine, 'POST', `/api/images/${ref.slice('image:'.length)}/save`, { path: FILE, format: 'exr' });
	return `a 4K EXR, ${FILE}`;
}

export async function viewer({ page }) {
	await switchArea(page, 'Node Editor', 'File Browser');
	const picture = page.locator('.ic-checker');
	await act(page, 'open a 4K EXR in the Image Viewer', async () => {
		await page.getByRole('option', { name: FILE }).dblclick();
		await picture.waitFor();
	});
	const box = await picture.boundingBox();
	const x = box.x + box.width / 2;
	const y = box.y + box.height / 2;
	await fps(page, 'pan the EXR (middle-drag) 60 steps', async () => {
		await page.mouse.move(x, y);
		await page.mouse.down({ button: 'middle' });
		for (let i = 0; i < 60; i++) {
			await page.mouse.move(x + i * 4, y + i * 2);
			await frames(page);
		}
		await page.mouse.up({ button: 'middle' });
	});
	await fps(page, 'zoom the EXR (wheel) 20 steps', async () => {
		await page.mouse.move(x, y);
		for (let i = 0; i < 20; i++) {
			await page.mouse.wheel(0, i < 10 ? -100 : 100);
			await frames(page);
		}
	});
	await act(page, 'save it as an EXR (half, ZIP)', () =>
		page.evaluate(async (file) => {
			const load = await fetch('/api/images/load', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ path: file }) });
			const { ref } = await load.json();
			const body = JSON.stringify({ path: 'Viewer 4K again.exr', format: 'exr' });
			const saved = await fetch(`/api/images/${ref.slice('image:'.length)}/save`, { method: 'POST', headers: { 'content-type': 'application/json' }, body });
			if (!saved.ok) throw new Error(await saved.text());
		}, FILE)
	);
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Image Viewer', 'Node Editor'));
}
