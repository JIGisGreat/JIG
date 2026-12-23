/* The design system's media and other containers in a widget
   (docs/editors/layout-editor/layout-document.md): an Accordion's sections, a Carousel and a
   Masonry Grid holding components, a Calendar Month holding a day, and a Video and a Map from the
   web loaded only when asked (F20i); a Video from the files folder sent in byte ranges, so it seeks
   (B89). */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
const text = (id: string, parent: string, words: string) => ({ id, type: 'text', parent, props: { text: s(words) } });

test('draws the containers and media, the web only when asked (F20i)', async ({ page }) => {
	const components = [
		{ id: 'ac', type: 'accordion', props: { labels: s('Alpha, Beta') } },
		text('a1', 'ac', 'Inside alpha'),
		text('a2', 'ac', 'Inside beta'),
		{ id: 'ca', type: 'carousel', props: { item_width: s(200) } },
		text('c1', 'ca', 'Slide one'),
		text('c2', 'ca', 'Slide two'),
		text('c3', 'ca', 'Slide three'),
		{ id: 'ma', type: 'masonry', props: { columns: s(2) } },
		text('m1', 'ma', 'Brick one'),
		text('m2', 'ma', 'Brick two'),
		{ id: 'cal', type: 'calendar', props: { value: s('2026-03-10'), marked: s(['2026-03-14']) } },
		{ id: 'cal_v', type: 'text', props: { text: { kind: 'control', component: 'cal' } } },
		{ id: 'vi', type: 'video', props: { src: s('https://videos.example/clip.mp4') } },
		{ id: 'mp', type: 'map', props: {} }
	];
	await page.request.post('/api/layouts', { data: { name: 'Media', components } });
	const requested: string[] = [];
	page.on('request', (r) => requested.push(r.url()));
	await page.route('https://www.openstreetmap.org/**', (r) => r.fulfill({ contentType: 'text/html', body: '<p>map</p>' }));

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Media', exact: true }).click();
	const canvas = page.locator('.wv').first();

	// In Edit mode every section is open, to pick what's in it.
	await expect(canvas.getByText('Inside beta')).toBeVisible();
	await page.locator('[data-wc="a2"]').click();
	await expect(page.locator('[data-wc="a2"]')).toHaveClass(/is-selected/);

	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Edit', exact: true }).click();

	// The first section starts open; opening another closes it.
	const alpha = canvas.getByRole('button', { name: 'Alpha' });
	const beta = canvas.getByRole('button', { name: 'Beta' });
	await expect(alpha).toHaveAttribute('aria-expanded', 'true');
	await expect(canvas.getByText('Inside beta')).toHaveCount(0);
	await beta.click();
	await expect(canvas.getByText('Inside beta')).toBeVisible();
	await expect(alpha).toHaveAttribute('aria-expanded', 'false');

	for (const words of ['Slide one', 'Brick one', 'Brick two']) await expect(canvas.getByText(words, { exact: true })).toBeVisible();

	// The carousel slides on by its Next, there while it doesn't all fit.
	const strip = page.locator('[data-wc="ca"] .sc-scroll');
	await page.locator('[data-wc="ca"]').getByRole('button', { name: 'Next' }).click();
	await expect.poll(() => strip.evaluate((el) => el.scrollLeft)).toBeGreaterThan(100);
	const one = await canvas.getByText('Brick one').boundingBox();
	const two = await canvas.getByText('Brick two').boundingBox();
	expect(two!.x).toBeGreaterThan(one!.x + 20);

	// A day picked on the month is its value.
	await expect(canvas.getByText('March 2026')).toBeVisible();
	await canvas.getByRole('button', { name: 'March 20, 2026' }).click();
	await expect(page.locator('[data-wc="cal_v"]')).toHaveText('2026-03-20');
	await canvas.getByRole('button', { name: 'Next month' }).click();
	await expect(canvas.getByText('April 2026')).toBeVisible();

	// The web waits to be asked.
	await expect(canvas.getByRole('button', { name: 'Show video from videos.example' })).toBeVisible();
	const show = canvas.getByRole('button', { name: 'Show map from www.openstreetmap.org' });
	await expect(show).toBeVisible();
	expect(requested.filter((u) => u.includes('videos.example') || u.includes('openstreetmap'))).toEqual([]);
	await show.click();
	await expect(canvas.locator('iframe')).toHaveAttribute('src', /openstreetmap\.org\/export\/embed\.html\?bbox=.*marker=43\.6532/);
	await expect(canvas.locator('iframe')).toHaveAttribute('sandbox', /allow-scripts/);
});

/** Silence as a WAV file, 8-bit mono at 8 kHz: what Chromium plays without codecs. */
function wav(seconds: number): Buffer {
	const rate = 8000;
	const head = Buffer.alloc(44);
	const size = rate * seconds;
	head.write('RIFF', 0);
	head.writeUInt32LE(36 + size, 4);
	head.write('WAVEfmt ', 8);
	head.writeUInt32LE(16, 16);
	head.writeUInt16LE(1, 20); // PCM
	head.writeUInt16LE(1, 22); // mono
	head.writeUInt32LE(rate, 24);
	head.writeUInt32LE(rate, 28);
	head.writeUInt16LE(1, 32);
	head.writeUInt16LE(8, 34);
	head.write('data', 36);
	head.writeUInt32LE(size, 40);
	return Buffer.concat([head, Buffer.alloc(size, 128)]);
}

test('a Video from the files folder is sent in ranges, and seeks (B89)', async ({ page }) => {
	const up = await page.request.put('/api/files/raw?path=b89%2Flong.wav', { data: wav(60) });
	expect(up.ok()).toBe(true);
	await page.request.post('/api/layouts', { data: { name: 'Recording', components: [{ id: 'vi', type: 'video', props: { src: s('b89/long.wav') } }] } });
	const ranged: number[] = [];
	page.on('response', (r) => {
		if (r.url().includes('/api/files/raw') && r.request().headers()['range']) ranged.push(r.status());
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Recording', exact: true }).click();

	const video = page.locator('[data-wc="vi"] video');
	await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.duration)).toBeCloseTo(60, 0);
	// Seekable to the end before it's loaded, which ranges give, then jumped to near it.
	expect(await video.evaluate((v: HTMLVideoElement) => v.seekable.end(v.seekable.length - 1))).toBeCloseTo(60, 0);
	const at = await video.evaluate(
		(v: HTMLVideoElement) =>
			new Promise<number>((done) => {
				v.addEventListener('seeked', () => done(v.currentTime), { once: true });
				v.currentTime = 45;
			})
	);
	expect(at).toBeCloseTo(45, 0);
	expect(ranged).toContain(206);
});
