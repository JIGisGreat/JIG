/* Background effects on pages (E132, docs/editors/layout-editor/layout.md#background-effects): a
   Page's picture dimmed and blurred and its effects added in the Layout Editor's Layout tab, drawn
   on its sheet; and published, its CSS effects in its stylesheet, its canvas effect drawn by the
   site's script, moving, and still for a reader who asks for less motion. The site is read back
   from its folder, as the publish page's spec reads it. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

/** A picture kept as a resource, its key. */
async function kept(page: Page, name: string, colour: string): Promise<string> {
	const png = await page.evaluate(async (fill) => {
		const c = document.createElement('canvas');
		[c.width, c.height] = [160, 90];
		const g = c.getContext('2d')!;
		g.fillStyle = fill;
		g.fillRect(0, 0, 160, 90);
		g.fillStyle = '#fff';
		g.fillRect(70, 0, 20, 90);
		const blob = await new Promise<Blob>((done) => c.toBlob((b) => done(b!), 'image/png'));
		return [...new Uint8Array(await blob.arrayBuffer())];
	}, colour);
	const res = await page.request.post(`/api/resources/images/upload?name=${encodeURIComponent(name)}`, { data: Buffer.from(png), headers: { 'content-type': 'application/octet-stream' } });
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

/** How many of a canvas's pixels have something drawn, and a sum of where they are. */
const inked = (canvas: ReturnType<Page['locator']>) => canvas.evaluate((c: HTMLCanvasElement) => {
	const d = c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data;
	let n = 0, at = 0;
	for (let i = 3; i < d.length; i += 4) if (d[i]) { n++; at = (at + i) % 1_000_003; }
	return `${n} ${at}`;
});

test('a Page’s picture is dimmed and blurred, and its effects drawn on its sheet (E132)', async ({ page }) => {
	await openLayout(page);
	const paper = await kept(page, 'Paper', '#36c');
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'page', name: 'Snowy',
			surface: { background: s('picture'), background_picture: s(paper), background_dim: s(40), background_blur: s(6) },
			components: [
				{ id: 'hero', type: 'column', props: { effects: s([{ id: 'd', effect: 'dots', twinkle: 'some' }]), padding: s('lg') } },
				{ id: 'h', type: 'text', parent: 'hero', props: { text: s('Hello, winter'), size: s('3xl') } }
			]
		}
	});
	const { id } = (await made.json()) as { id: string };
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: /Snowy/ }).click();
	const look = page.locator('.fs-look');
	await expect(look).toBeVisible();
	// Dim a layer over the picture, Blur under what's on it.
	expect(await look.evaluate((el) => [getComputedStyle(el).backgroundImage.startsWith('linear-gradient'), getComputedStyle(el, '::before').backdropFilter])).toEqual([true, 'blur(6px)']);
	// The Column's dots, in its own box.
	await expect(page.locator('.wn--column .grid-wrap.grid-dot')).toHaveCount(1);
	await expect(page.locator('.wn--column .grid-twinkle')).toHaveCount(12);

	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Layout', exact: true }).click();
	await expect(sidebar.getByRole('slider', { name: 'Dim' })).toBeVisible();
	await expect(sidebar.getByRole('slider', { name: 'Blur' })).toBeVisible();
	await sidebar.getByRole('button', { name: 'Add Effect' }).click();
	await page.getByRole('menuitem', { name: 'Snow', exact: true }).click();
	const snow = look.locator('canvas.snow-wrap');
	await expect(snow).toHaveCount(1);
	const first = await inked(snow);
	await expect.poll(() => inked(snow)).not.toBe(first);
	await sidebar.getByRole('button', { name: 'Add Effect' }).click();
	await page.getByRole('menuitem', { name: 'Gradient', exact: true }).click();
	await expect(look.locator(':scope > .se .bg-gradient')).toHaveCount(1);
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).hover();
	await page.keyboard.press('Control+s');
	await expect.poll(async () => {
		const got = (await (await page.request.get(`/api/layouts/${id}`)).json()) as { surface: { effects?: { value: { effect: string }[] } } };
		return got.surface.effects?.value.map((l) => l.effect);
	}).toEqual(['snow', 'gradient']);
});

test('a published Page draws its effects: CSS in its stylesheet, a canvas by the site’s script, still for less motion (E132)', async ({ page }) => {
	await openLayout(page);
	const paper = await kept(page, 'Paper', '#36c');
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'page', name: 'Winter',
			surface: {
				background: s('picture'), background_picture: s(paper), background_dim: s(30), background_blur: s(4),
				effects: s([{ id: 'g', effect: 'grid', pulses: 'many' }, { id: 's', effect: 'snow', amount: 'dense' }])
			},
			components: [{ id: 'h', type: 'text', props: { text: s('Hello, winter'), size: s('3xl') } }]
		}
	});
	const layout = ((await made.json()) as { key: string }).key;
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Snow' } })).json()) as { id: string; folder: string };
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address: '/' } });
	expect(done.ok(), await done.text()).toBe(true);
	expect(((await done.json()) as { still: string[] }).still).toEqual([]);
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});

	await page.goto('http://site.test/');
	await expect(page.getByText('Hello, winter')).toBeVisible();
	// One script, the effects', for the canvas; the grid and the picture's look are CSS.
	expect(await page.evaluate(() => [...document.scripts].map((s) => new URL(s.src).pathname))).toEqual([expect.stringMatching(/^\/assets\/[0-9a-f]{16}\.js$/)]);
	const pub = page.locator('.pub');
	expect(await pub.evaluate((el) => getComputedStyle(el, '::before').backdropFilter)).toBe('blur(4px)');
	await expect(page.locator('.grid-wrap.grid-line')).toHaveCount(1);
	await expect(page.locator('.grid-pulse').first()).toBeVisible();
	const snow = page.locator('[data-jig-effect="snow"] canvas');
	await expect.poll(() => inked(snow).then((v) => Number(v.split(' ')[0]))).toBeGreaterThan(0);
	const moving = await inked(snow);
	await expect.poll(() => inked(snow)).not.toBe(moving);
	// Kept in the window as it scrolls: as tall as the window.
	expect(await snow.evaluate((c) => Math.round(c.getBoundingClientRect().height))).toBe(await page.evaluate(() => innerHeight));

	// A reader whose system asks for less motion: drawn once and still, the pulses gone.
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await page.reload();
	await expect.poll(() => inked(snow).then((v) => Number(v.split(' ')[0]))).toBeGreaterThan(0);
	const still = await inked(snow);
	await page.waitForTimeout(500);
	expect(await inked(snow)).toBe(still);
	await expect(page.locator('.grid-pulse').first()).toBeHidden();
});

/** The Layout Editor showing a layout, by its name. */
async function showLayout(page: Page, name: RegExp) {
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name }).click();
}

const SHOTS = '.scratch/e132';

test('a Page’s own picture takes its own Dim and Blur, not its Web Template’s (E132)', async ({ page }) => {
	await openLayout(page);
	const paper = await kept(page, 'Paper', '#36c');
	const template = await page.request.post('/api/layouts', {
		data: {
			type: 'web_template', name: 'Misty',
			surface: { background: s('picture'), background_picture: s(paper), background_dim: s(20), background_blur: s(12) },
			components: [{ id: 'slot', type: 'slot', props: { name: s('Content') } }]
		}
	});
	const key = ((await template.json()) as { key: string }).key;
	const made = (blur?: number) => page.request.post('/api/layouts', {
		data: {
			type: 'page', name: blur === undefined ? 'Sharp' : 'Soft', template: key,
			surface: { background: s('picture'), background_picture: s(paper), background_dim: s(50), ...(blur === undefined ? {} : { background_blur: s(blur) }) },
			components: [{ id: 'h', type: 'text', props: { text: s('Hello, mist'), size: s('3xl') } }]
		}
	});
	expect((await made()).ok()).toBe(true);
	expect((await made(5)).ok()).toBe(true);
	await showLayout(page, /Sharp/);
	const look = page.locator('.fs-look');
	await expect(look).toBeVisible();
	const state = () => look.evaluate((el) => [getComputedStyle(el, '::before').backdropFilter, el.getAttribute('style')?.includes('--picture-blur') ?? false]);
	// The page's picture, dimmed 50 and not blurred: the template's 12 pixels aren't its own.
	expect(await state()).toEqual(['none', false]);
	expect(await look.evaluate((el) => getComputedStyle(el).backgroundImage)).toContain('linear-gradient(');
	await page.screenshot({ path: `${SHOTS}/template-blur-page-sharp.png` });
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: /Soft/ }).click();
	await expect.poll(async () => (await state())[0]).toBe('blur(5px)');
	await page.screenshot({ path: `${SHOTS}/template-blur-page-soft.png` });
});

test('a blurred background is drawn in place on every container, positioned or not (E132)', async ({ page }) => {
	await openLayout(page);
	const paper = await kept(page, 'Paper', '#36c');
	const blurred = { background: s('picture'), background_picture: s(paper), background_blur: s(6), padding: s('md') };
	const inside = (parent: string) => ({ id: `${parent}-t`, type: 'text', parent, props: { text: s(`In ${parent}`) } });
	await page.request.post('/api/layouts', {
		data: {
			type: 'page', name: 'Blurs',
			components: [
				...['column', 'row', 'grid', 'stack', 'card'].flatMap((type) => [{ id: type, type, props: blurred }, inside(type)])
			]
		}
	});
	await showLayout(page, /Blurs/);
	await expect(page.locator('.fs-look')).toBeVisible();
	const boxes = page.locator('.fs-look [style*="--picture-blur:"]');
	await expect.poll(() => boxes.count()).toBeGreaterThanOrEqual(5);
	const placed = () => boxes.evaluateAll((els) => els.map((el) => {
		const pseudo = getComputedStyle(el, '::before');
		return {
			blur: pseudo.backdropFilter, position: getComputedStyle(el).position === 'static' ? 'static' : 'placed',
			w: Math.abs(parseFloat(pseudo.width) - (el as HTMLElement).clientWidth) < 1.5, h: Math.abs(parseFloat(pseudo.height) - (el as HTMLElement).clientHeight) < 1.5
		};
	}));
	for (const got of await placed()) expect(got).toEqual({ blur: 'blur(6px)', position: 'placed', w: true, h: true });
	// Whatever its design-system component positions itself: still its own box.
	for (const position of ['absolute', 'sticky', 'fixed']) {
		await boxes.first().evaluate((el, p) => { (el as HTMLElement).style.position = p; }, position);
		const [first] = await placed();
		expect(first.blur, position).toBe('blur(6px)');
		expect(first.w && first.h, position).toBe(true);
	}
});

test('a flowing page’s effects keep covering its view at any zoom (E132)', async ({ page }) => {
	await openLayout(page);
	const long = Array.from({ length: 40 }, (_, i) => ({ id: `t${i}`, type: 'text', props: { text: s(`Line ${i + 1}`), size: s('xl') } }));
	await page.request.post('/api/layouts', {
		data: {
			type: 'page', name: 'Tall',
			surface: { background: s('colour'), effects: s([{ id: 'g', effect: 'gradient' }]) },
			components: long
		}
	});
	await showLayout(page, /Tall/);
	const scroller = page.locator('.fs');
	const layer = page.locator('.fs-look > .se > .se-view');
	await expect(layer).toBeVisible();
	const controls = page.getByRole('toolbar', { name: 'Page view controls' });
	const covers = async (label: string) => {
		const r = await page.evaluate(() => {
			const box = (q: string) => document.querySelector(q)!.getBoundingClientRect();
			const [fs, sheet, se] = [box('.fs'), box('.fs-sheet'), box('.fs-look > .se > .se-view')];
			return { fs: [fs.top, fs.bottom], sheet: [sheet.top, sheet.bottom, sheet.left, sheet.right], se: [se.top, se.bottom, se.left, se.right], bar: document.querySelector('.fs-top')?.getBoundingClientRect().bottom ?? fs.top };
		});
		// Across, the whole sheet; down, the sheet's part in view, below the bar.
		expect(r.se[2], label).toBeCloseTo(r.sheet[2], 0);
		expect(r.se[3], label).toBeCloseTo(r.sheet[3], 0);
		const [from, to] = [Math.max(r.sheet[0], r.bar), Math.min(r.sheet[1], r.fs[1])];
		expect(r.se[0], `${label} top`).toBeLessThanOrEqual(from + 1.5);
		expect(r.se[1], `${label} bottom`).toBeGreaterThanOrEqual(to - 1.5);
		// Never taller than the view, nor than the sheet.
		expect(r.se[1] - r.se[0], `${label} height`).toBeLessThanOrEqual(Math.min(r.fs[1] - r.fs[0], r.sheet[1] - r.sheet[0]) + 1.5);
	};
	const scrolled = async (to: number, label: string) => {
		await scroller.evaluate((el, y) => { el.scrollTop = y; }, to);
		await page.waitForTimeout(100);
		await covers(label);
	};
	for (const [name, button, shot] of [['out', 'Zoom Out', 'zoomed-out'], ['in', 'Zoom In', 'zoomed-in']] as const) {
		for (let i = 0; i < 3; i++) await controls.getByRole('button', { name: button }).click();
		await scrolled(0, `${name} top`);
		await scrolled(300, `${name} 300`);
		await scrolled(100000, `${name} end`);
		await scrolled(150, `${name} 150`);
		await page.screenshot({ path: `${SHOTS}/${shot}-flowing.png` });
		await controls.getByRole('button', { name: 'Fit Page' }).click();
		await scroller.evaluate((el) => { el.scrollTop = 0; });
	}
});

test('a sized page’s effects and blur cover its whole sheet at any zoom (E132)', async ({ page }) => {
	await openLayout(page);
	const paper = await kept(page, 'Paper', '#36c');
	await page.request.post('/api/layouts', {
		data: {
			type: 'page', name: 'Card', page: { w: 600, h: 400 },
			surface: { background: s('picture'), background_picture: s(paper), background_blur: s(8), effects: s([{ id: 'g', effect: 'gradient' }]) },
			components: [{ id: 'h', type: 'text', props: { text: s('Sized') }, box: { x: 10, y: 10, w: 300, h: 40 } }]
		}
	});
	await showLayout(page, /Card/);
	const controls = page.getByRole('toolbar', { name: 'Page view controls' });
	await expect(page.locator('.pc-page > .se')).toBeVisible();
	for (const [button, shot] of [['Zoom Out', 'zoomed-out'], ['Zoom In', 'zoomed-in']] as const) {
		for (let i = 0; i < 2; i++) await controls.getByRole('button', { name: button }).click();
		await expect.poll(() => page.evaluate(() => {
			const r = (q: string) => document.querySelector(q)!.getBoundingClientRect();
			const [sheet, se] = [r('.pc-page'), r('.pc-page > .se > .se-view')];
			const blur = getComputedStyle(document.querySelector('.pc-page')!, '::before');
			return [se.left - sheet.left, se.top - sheet.top, se.width - sheet.width, se.height - sheet.height].map((n) => Math.round(Math.abs(n))).concat(blur.backdropFilter === 'blur(8px)' ? 1 : 0);
		})).toEqual([0, 0, 0, 0, 1]);
		await page.screenshot({ path: `${SHOTS}/${shot}-sized.png` });
	}
});
