/* Render Layout (docs/editors/layout-editor/running-and-rendering.md#rendering): pages drawn by the
   engine's own headless Chromium from the print page, as the editor draws it, its parameters given,
   to a PDF and a picture. The suite's engine uses Playwright's Chromium (`JIG_CHROMIUM`) and opens
   the print page on Vite (`JIG_DEV_EDITOR`), in playwright.config.ts. */

import { writeFileSync } from 'node:fs';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

test('draws a page with its parameters to a PDF and a picture (F28a)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'layout',
			name: 'Poster',
			page: { w: 400, h: 300 },
			surface: { background: s('#336699') },
			parameters: [{ id: 'title', name: 'Title', type: 'string', default: 'Untitled' }],
			components: [{ id: 't', type: 'text', props: { text: { kind: 'param', param: 'title' }, size: s('xl') }, box: { x: 20, y: 20, w: 360, h: 80 } }]
		}
	});
	expect(made.ok()).toBe(true);
	const { id } = (await made.json()) as { id: string };

	const pdf = await page.request.post(`/api/layouts/${id}/render`, { data: { path: 'out/poster.pdf', values: { Title: 'Hello there' } } });
	expect(pdf.ok(), await pdf.text()).toBe(true);
	const info = (await (await page.request.get('/api/files/pdf?path=out/poster.pdf')).json()) as { pages: number; width: number; height: number };
	expect(info.pages).toBe(1);
	expect([Math.round(info.width), Math.round(info.height)]).toEqual([300, 225]);

	const png = await page.request.post(`/api/layouts/${id}/render`, { data: { path: 'out/poster.png', values: { title: 'Hello there' }, scale: 1 } });
	expect(png.ok(), await png.text()).toBe(true);
	expect(((await png.json()) as { paths: string[] }).paths).toHaveLength(1);

	// The picture: the page's own colour, and the title drawn on it.
	await page.goto('/');
	const seen = await page.evaluate(async () => {
		const img = await createImageBitmap(await (await fetch('/api/files/raw?path=out/poster.png')).blob());
		const c = document.createElement('canvas');
		[c.width, c.height] = [img.width, img.height];
		const g = c.getContext('2d')!;
		g.drawImage(img, 0, 0);
		const at = (x: number, y: number) => [...g.getImageData(x, y, 1, 1).data.slice(0, 3)];
		const text = g.getImageData(20, 20, 360, 80).data;
		let other = 0;
		for (let i = 0; i < text.length; i += 4) if (Math.abs(text[i] - 0x33) + Math.abs(text[i + 2] - 0x99) > 60) other++;
		return { size: [c.width, c.height], corner: at(5, 5), other };
	});
	expect(seen.size).toEqual([400, 300]);
	expect(seen.corner).toEqual([0x33, 0x66, 0x99]);
	expect(seen.other).toBeGreaterThan(100);

	// A widget has no page to render.
	const widget = (await (await page.request.post('/api/layouts', { data: { name: 'Clock' } })).json()) as { id: string };
	const refused = await page.request.post(`/api/layouts/${widget.id}/render`, { data: { path: 'clock.pdf' } });
	expect(refused.status()).toBe(400);
});

test('draws a layout’s pages over their templates, numbered (F28b)', async ({ page }) => {
	const post = async (data: unknown) => {
		const res = await page.request.post('/api/layouts', { data });
		expect(res.ok(), await res.text()).toBe(true);
		return (await res.json()) as { id: string; key: string };
	};
	const size = { w: 400, h: 300 };
	const template = await post({
		type: 'page_template',
		name: 'Banner',
		page: size,
		surface: { background: s('#cc3333') },
		parameters: [{ id: 'who', name: 'Client', type: 'string', default: '' }],
		components: [{ id: 'f', type: 'text', props: { text: { kind: 'param', param: 'who' } }, box: { x: 20, y: 260, w: 360, h: 30 } }]
	});
	const numbered = (id: string) => ({ id, type: 'text', props: { text: s('Page {page} of {pages}') }, box: { x: 20, y: 20, w: 360, h: 40 } });
	const deck = await post({
		type: 'layout',
		name: 'Deck',
		page: size,
		surface: { background: s('#336699') },
		parameters: [{ id: 'client', name: 'Client', type: 'string', default: '' }],
		pages: [
			{ components: [numbered('a')], template: template.key },
			{ components: [numbered('b')], notes: 'No template here' },
			{ components: [numbered('c')], template: template.key }
		]
	});

	// The print page, given the job Render Layout's pass would give it.
	await page.route('**/api/print', (route) => route.fulfill({ json: { layout: deck.key, copies: [{ values: { client: 'Acme' }, templates: { [template.key]: { who: 'Acme' } } }] } }));
	await page.goto('/print');
	await expect(page.locator('html')).toHaveAttribute('data-print', 'ready');
	await expect(page.locator('html')).toHaveAttribute('data-pages', '3');
	const pages = page.locator('.pp');
	await expect(pages).toHaveCount(3);
	await expect(pages.nth(0)).toContainText('Page 1 of 3');
	await expect(pages.nth(1)).toContainText('Page 2 of 3');
	await expect(pages.nth(2)).toContainText('Page 3 of 3');
	// The template under the first and last, its parameter from the layout's of its name.
	await expect(pages.nth(0).locator('.pp-under')).toContainText('Acme');
	await expect(pages.nth(1).locator('.pp-under')).toHaveCount(0);
	await expect(pages.nth(2).locator('.pp-under')).toContainText('Acme');

	// Rendered by Chromium: a page each, the template's colour on its pages.
	const png = await page.request.post(`/api/layouts/${deck.id}/render`, { data: { path: 'out/deck.png', values: { Client: 'Acme' }, scale: 1 } });
	expect(png.ok(), await png.text()).toBe(true);
	const paths = ((await png.json()) as { paths: string[] }).paths;
	expect(paths.map((p) => p.split('/').pop())).toEqual(['deck 1.png', 'deck 2.png', 'deck 3.png']);
	await page.unrouteAll();
	await page.goto('/');
	const corners = await page.evaluate(async (names) => {
		const out: number[][] = [];
		for (const name of names) {
			const img = await createImageBitmap(await (await fetch(`/api/files/raw?path=out/${encodeURIComponent(name)}`)).blob());
			const c = document.createElement('canvas');
			[c.width, c.height] = [img.width, img.height];
			const g = c.getContext('2d')!;
			g.drawImage(img, 0, 0);
			out.push([...g.getImageData(5, 5, 1, 1).data.slice(0, 3)]);
		}
		return out;
	}, ['deck 1.png', 'deck 2.png', 'deck 3.png']);
	expect(corners).toEqual([[0xcc, 0x33, 0x33], [0x33, 0x66, 0x99], [0xcc, 0x33, 0x33]]);

	const pdf = await page.request.post(`/api/layouts/${deck.id}/render`, { data: { path: 'out/deck.pdf' } });
	expect(pdf.ok(), await pdf.text()).toBe(true);
	const info = (await (await page.request.get('/api/files/pdf?path=out/deck.pdf')).json()) as { pages: number };
	expect(info.pages).toBe(3);
});

test('draws a copy of the pages for each item, with what its data sources gave (F28f)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'layout',
			name: 'Letters',
			page: { w: 400, h: 300 },
			parameters: [{ id: 'who', name: 'Name', type: 'string', default: '' }],
			sources: [{ id: 'greet', name: 'Greeting', workflow: '', update: 'load', inputs: {} }],
			pages: [
				{ components: [
					{ id: 'n', type: 'text', props: { text: { kind: 'param', param: 'who' } }, box: { x: 20, y: 20, w: 360, h: 40 } },
					{ id: 'g', type: 'text', props: { text: { kind: 'output', source: 'greet', output: 'text' } }, box: { x: 20, y: 80, w: 360, h: 40 } },
					{ id: 'p', type: 'text', props: { text: s('{page} of {pages}') }, box: { x: 20, y: 140, w: 360, h: 40 } }
				] },
				{ components: [] }
			]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const { id, key } = (await made.json()) as { id: string; key: string };

	// The print page, given two copies as a mail merge's pass gives them: each its own values and
	// outputs, its pages numbered by themselves.
	const copies = [
		{ values: { who: 'Ann' }, sources: { greet: { text: 'Dear Ann' } } },
		{ values: { who: 'Bo' }, sources: { greet: { text: 'Dear Bo' } } }
	];
	await page.route('**/api/print', (route) => route.fulfill({ json: { layout: key, copies } }));
	await page.goto('/print');
	await expect(page.locator('html')).toHaveAttribute('data-print', 'ready');
	await expect(page.locator('html')).toHaveAttribute('data-pages', '4');
	const pages = page.locator('.pp');
	await expect(pages).toHaveCount(4);
	await expect(pages.nth(0)).toContainText('Ann');
	await expect(pages.nth(0)).toContainText('Dear Ann');
	await expect(pages.nth(0)).toContainText('1 of 2');
	await expect(pages.nth(2)).toContainText('Dear Bo');
	await expect(pages.nth(2)).toContainText('1 of 2');
	await page.unrouteAll();

	// Rendered by Chromium, its source left without a workflow: three items, six pages.
	const items = [{ name: 'Ann' }, 'Bo', { NAME: 'Cy' }];
	const pdf = await page.request.post(`/api/layouts/${id}/render`, { data: { path: 'out/letters.pdf', items } });
	expect(pdf.ok(), await pdf.text()).toBe(true);
	const info = (await (await page.request.get('/api/files/pdf?path=out/letters.pdf')).json()) as { pages: number };
	expect(info.pages).toBe(6);
});

test('draws Make PDF’s charts as pictures (F28h)', async ({ page }) => {
	const chart = { title: { text: 'Sales' }, xAxis: { type: 'category', data: ['Jan', 'Feb'] }, yAxis: { type: 'value' }, series: [{ type: 'bar', data: [3, 5] }] };
	const text = `# Report\n\n\`\`\`chart\n${JSON.stringify(chart)}\n\`\`\`\n`;
	const make = (file: string) => ({
		id: 'make', name: 'Make',
		root: 'root',
		groups: {
			root: {
				name: 'Make',
				interface: { inputs: [], outputs: [{ id: 'p', name: 'Path', type: 'string' }] },
				nodes: [
					{ id: 'm', type: 'document.make_pdf', values: { text, file } },
					{ id: 'out', type: 'core.group_output' }
				],
				links: [{ id: 'l', from: ['m', 'path'], to: ['out', 'p'] }]
			}
		}
	});
	const raw = (path: string) => page.request.get(`/api/files/raw?path=${encodeURIComponent(path)}`);
	for (const file of ['out/report.typ', 'out/report.pdf']) {
		const ran = await page.request.post('/api/run', { data: { workflow: make(file) } });
		expect(ran.ok(), await ran.text()).toBe(true);
		await expect.poll(async () => (await raw(file)).status(), { timeout: 30_000 }).toBe(200);
	}
	// Drawn by the window's own charts, as SVG: its labels, in the theme's first colour.
	const svg = await (await raw('out/report pictures/chart-1.svg')).text();
	expect(svg).toMatch(/^<svg/);
	expect(svg).toContain('>Sales<');
	expect(svg).toContain('>Feb<');
	expect(await (await raw('out/report.typ')).text()).toContain('image("report pictures/chart-1.svg", width: 100%, alt: "Sales")');
	expect((await (await raw('out/report.pdf')).body()).subarray(0, 5).toString()).toBe('%PDF-');
});

test('waits for a page’s charts before it’s drawn (F28i)', async ({ page }) => {
	const chart = { dataset: { source: [{ Q: 'Q1', Sales: 3 }, { Q: 'Q2', Sales: 5 }] }, xAxis: { type: 'category' }, yAxis: { type: 'value' }, series: [{ type: 'bar' }] };
	const made = await page.request.post('/api/layouts', {
		data: { type: 'layout', name: 'Chart', page: { w: 400, h: 300 }, pages: [{ components: [{ id: 'c', type: 'chart', props: { chart: s(chart), chart_height: s(280) }, box: { x: 10, y: 10, w: 380, h: 280 } }] }] }
	});
	const { id } = (await made.json()) as { id: string };
	const png = await page.request.post(`/api/layouts/${id}/render`, { data: { path: 'out/chart.png', scale: 1 } });
	expect(png.ok(), await png.text()).toBe(true);
	// Its bars, coloured, rather than the empty page an unfinished chart left.
	await page.goto('/');
	const coloured = await page.evaluate(async () => {
		const img = await createImageBitmap(await (await fetch('/api/files/raw?path=out/chart.png')).blob());
		const c = document.createElement('canvas');
		[c.width, c.height] = [img.width, img.height];
		const g = c.getContext('2d')!;
		g.drawImage(img, 0, 0);
		const d = g.getImageData(0, 0, c.width, c.height).data;
		let n = 0;
		for (let i = 0; i < d.length; i += 4) if (Math.max(d[i], d[i + 1], d[i + 2]) - Math.min(d[i], d[i + 1], d[i + 2]) > 80) n++;
		return n;
	});
	expect(coloured).toBeGreaterThan(5000);
});

test('draws pictures, videos and maps from the web as empty frames, and says which it left out', async ({ page }, info) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'layout',
			name: 'Web Things',
			page: { w: 400, h: 600 },
			components: [
				{ id: 'i', type: 'image', props: { src: s('https://pictures.example/a.png') }, box: { x: 20, y: 20, w: 360, h: 120 } },
				{ id: 'm', type: 'markdown', props: { text: s('![Cat](https://pictures.example/cat.png)') }, box: { x: 20, y: 160, w: 360, h: 120 } },
				{ id: 'v', type: 'video', props: { src: s('https://videos.example/v.mp4') }, box: { x: 20, y: 300, w: 360, h: 120 } },
				{ id: 'p', type: 'map', props: {}, box: { x: 20, y: 440, w: 360, h: 140 } }
			]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const { id } = (await made.json()) as { id: string };
	const res = await page.request.post(`/api/layouts/${id}/render`, { data: { path: 'web.png', scale: 1 } });
	expect(res.ok(), await res.text()).toBe(true);
	const { skipped } = (await res.json()) as { skipped: string[] };
	expect(skipped).toEqual(expect.arrayContaining(['https://pictures.example/a.png', 'https://pictures.example/cat.png', 'https://videos.example/v.mp4', 'Map (www.openstreetmap.org)']));
	expect(skipped).toHaveLength(4);
	// Kept for looking at: frames, no “Show picture from …”.
	const png = await page.request.get('/api/files/raw?path=web.png');
	writeFileSync(info.outputPath('web.png'), await png.body());
});

test('a chart’s, an avatar’s and the page’s pictures from the web are left out too, with no button', async ({ page }) => {
	const chart = { xAxis: { type: 'category', data: ['A'] }, yAxis: { type: 'value' }, series: [{ type: 'scatter', symbol: 'image://https://pictures.example/dot.png', data: [3] }] };
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'layout',
			name: 'More Web Things',
			page: { w: 400, h: 400 },
			surface: { background: s('picture'), background_picture: s('https://pictures.example/bg.png') },
			components: [
				{ id: 'c', type: 'chart', props: { chart: s(chart), chart_height: s(200) }, box: { x: 10, y: 10, w: 380, h: 200 } },
				{ id: 'a', type: 'avatar', props: { name: s('Zed'), picture: s('https://pictures.example/ann.png'), size: s(40) }, box: { x: 10, y: 230, w: 60, h: 60 } }
			]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const { id, key } = (await made.json()) as { id: string; key: string };
	const left = ['https://pictures.example/dot.png', 'https://pictures.example/ann.png', 'https://pictures.example/bg.png'];

	// The print page: no Show Pictures button, the avatar an empty frame rather than its initials.
	await page.route('**/api/print', (route) => route.fulfill({ json: { layout: key, copies: [{ values: {} }] } }));
	await page.goto('/print');
	await expect(page.locator('html')).toHaveAttribute('data-print', 'ready');
	await expect(page.getByRole('button', { name: /^Show pictures? from/ })).toHaveCount(0);
	await expect(page.locator('.pp img[src^="data:image/svg+xml"]')).toHaveCount(1);
	await expect(page.locator('.pp').getByText('Z', { exact: true })).toHaveCount(0);
	expect(await page.evaluate(() => (window as unknown as { jigSkipped: string[] }).jigSkipped)).toEqual(expect.arrayContaining(left));
	await page.unrouteAll();

	// Rendered: each in Skipped.
	const res = await page.request.post(`/api/layouts/${id}/render`, { data: { path: 'more-web.png', scale: 1 } });
	expect(res.ok(), await res.text()).toBe(true);
	const { skipped } = (await res.json()) as { skipped: string[] };
	expect([...skipped].sort()).toEqual([...left].sort());
});

test('renders from the Layout Editor’s Layout menu', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: { type: 'layout', name: 'Flyer', page: { w: 400, h: 300 }, components: [{ id: 't', type: 'text', props: { text: s('Hi') }, box: { x: 20, y: 20, w: 200, h: 40 } }] }
	});
	expect(made.ok(), await made.text()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Flyer' }).click();
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Layout', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Render…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Render “Flyer”' });
	await expect(dialog.getByRole('textbox', { name: 'File name' })).toHaveValue('Flyer.pdf');
	await dialog.getByRole('button', { name: 'Render', exact: true }).click();
	await expect(page.locator('.toast-message', { hasText: 'Rendered Flyer to Flyer.pdf' })).toBeVisible();
	const info = (await (await page.request.get('/api/files/pdf?path=Flyer.pdf')).json()) as { pages: number };
	expect(info.pages).toBe(1);
});
