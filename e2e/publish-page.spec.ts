/* Publish Page and Publish Post (docs/library/sites/publishing.md#publishing-a-page, #posts): a
   Page, or a post in its Web Template, drawn by the engine's own headless Chromium from the publish
   page into a site's folder, and that folder read back as a reader's browser would, from an address
   of its own, with nothing from JIG but its files. The suite's engine uses Playwright's Chromium,
   as Render Layout's spec does. What spans pages (#what-spans-pages): a list of the latest posts
   and a working Search; and a Form (#forms), its fields plain HTML and its proof of work done by
   the site's script; and Tabs, an Accordion and a Carousel a visitor moves
   (#what-a-visitor-can-use). */

import { createHash } from 'node:crypto';
import { expect, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

test('publishes a page that reads on its own, its files beside it (F34a)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'page',
			name: 'Hello',
			description: 'A first page',
			surface: { background: s('#336699') },
			parameters: [{ id: 'who', name: 'Who', type: 'string', default: 'nobody' }],
			components: [
				{ id: 't', type: 'text', props: { text: { kind: 'param', param: 'who' }, size: s('xl') } },
				{ id: 'b', type: 'button', props: { label: s('Press') } }
			]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const layout = ((await made.json()) as { key: string }).key;
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Blog' } })).json()) as { id: string; folder: string };

	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address: '/hello/', values: { Who: 'Readers' } } });
	expect(done.ok(), await done.text()).toBe(true);
	const got = (await done.json()) as { address: string; path: string; still: string[] };
	expect(got.address).toBe('/hello/');
	expect(got.still).toEqual(['Button (b)']);

	// The site, served from an address of its own out of its folder, as the public server will.
	const asked: string[] = [];
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		asked.push(path);
		const file = `${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(file)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
	await page.goto('http://site.test/hello/');
	await expect(page).toHaveTitle('Hello · Blog');
	await expect(page.getByText('Readers')).toBeVisible();
	await expect(page.getByRole('button', { name: 'Press' })).toBeVisible();
	const look = await page.evaluate(() => {
		const pub = document.querySelector<HTMLElement>('.pub')!;
		return { scripts: document.scripts.length, background: getComputedStyle(pub).backgroundColor, tall: pub.offsetHeight >= innerHeight };
	});
	expect(look).toEqual({ scripts: 0, background: 'rgb(51, 102, 153)', tall: true });
	// Its stylesheet came from the site's own files, named by its contents.
	expect(asked.some((p) => /^\/assets\/[0-9a-f]{16}\.css$/.test(p))).toBe(true);
	expect(asked.every((p) => p === '/hello/' || p.startsWith('/assets/'))).toBe(true);
});

test('publishes a post, a record drawn in the site’s Web Template (F34c)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'web_template',
			name: 'Post',
			parameters: [
				{ id: 'title', name: 'Title', type: 'string', default: '' },
				{ id: 'body', name: 'Body', type: 'string', default: '' }
			],
			components: [
				{ id: 'h', type: 'text', props: { text: { kind: 'param', param: 'title' }, size: s('xl') } },
				{ id: 'm', type: 'markdown', props: { text: { kind: 'param', param: 'body' } } }
			]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const template = ((await made.json()) as { key: string }).key;
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Posts', template } })).json()) as { id: string; folder: string; posts: string };
	const record = await page.request.post('/api/database/records', {
		data: { table: site.posts, data: { title: 'Hello, World!', body: 'Some **bold** words', summary: 'A first post' } }
	});
	expect(record.ok(), await record.text()).toBe(true);
	const post = ((await record.json()) as { id: string }).id;

	const done = await page.request.post(`/api/sites/${site.id}/posts/publish`, { data: { post } });
	expect(done.ok(), await done.text()).toBe(true);
	const got = (await done.json()) as { address: string; status: string };
	expect(got.status).toBe('published');
	expect(got.address).toMatch(/^\/\d{4}\/hello-world\/$/);

	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const file = `${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(file)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
	await page.goto(`http://site.test${got.address}`);
	await expect(page).toHaveTitle('Hello, World! · Posts');
	await expect(page.getByText('Hello, World!')).toBeVisible();
	await expect(page.locator('strong', { hasText: 'bold' })).toBeVisible();
	expect(await page.locator('meta[name="description"]').getAttribute('content')).toBe('A first post');
});

test('lists the latest posts and searches them on the published page (F34d)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'web_template',
			name: 'Post',
			parameters: [
				{ id: 'title', name: 'Title', type: 'string', default: '' },
				{ id: 'latest', name: 'Latest', type: 'json', default: [] }
			],
			components: [
				{ id: 'h', type: 'text', props: { text: { kind: 'param', param: 'title' }, size: s('xl') } },
				{ id: 'l', type: 'linklist', props: { items: { kind: 'param', param: 'latest' } } },
				{ id: 'q', type: 'search', props: { placeholder: s('Search the blog') } }
			]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const template = ((await made.json()) as { key: string }).key;
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Lists', template } })).json()) as { id: string; folder: string; posts: string };
	const publish = async (title: string, date: string, summary: string) => {
		const record = await page.request.post('/api/database/records', { data: { table: site.posts, data: { title, date, summary } } });
		expect(record.ok(), await record.text()).toBe(true);
		const done = await page.request.post(`/api/sites/${site.id}/posts/publish`, { data: { post: ((await record.json()) as { id: string }).id } });
		expect(done.ok(), await done.text()).toBe(true);
		const got = (await done.json()) as { address: string; still: string[] };
		expect(got.still).toEqual([]);
		return got.address;
	};
	const first = await publish('First Light', '2026-01-01T00:00:00Z', 'Where it began');
	await publish('Second Wind', '2026-02-01T00:00:00Z', 'Going on');
	// The first post is drawn again in the background, its Latest now holding both.
	await expect.poll(async () => {
		const got = (await (await page.request.get(`/api/sites/${site.id}`)).json()) as { pages: { address: string; values: { latest?: unknown[] } }[] };
		return got.pages.find((p) => p.address === first)?.values.latest?.length;
	}).toBe(2);

	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const file = `${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(file)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
	await page.goto(`http://site.test${first}`);
	const link = page.getByRole('link', { name: 'Second Wind' });
	await expect(link).toHaveAttribute('href', '../../2026/second-wind/');
	expect(await link.getAttribute('target')).toBeNull();
	// The site's one script: its search reads the index and lists what matches, linked.
	expect(await page.evaluate(() => [...document.scripts].map((s) => new URL(s.src).pathname))).toEqual([expect.stringMatching(/^\/assets\/[0-9a-f]{16}\.js$/)]);
	await page.getByRole('searchbox', { name: 'Search the blog' }).fill('wind');
	const found = page.locator('[data-jig-results] a');
	await expect(found).toHaveCount(1);
	await expect(found).toContainText('Going on');
	await page.getByRole('searchbox', { name: 'Search the blog' }).fill('nothing here');
	await expect(page.getByText('No posts match')).toBeVisible();
	await page.getByRole('searchbox', { name: 'Search the blog' }).fill('first');
	await found.click();
	await expect(page).toHaveURL(`http://site.test${first}`);
});

test('a Form on a published page proves its work and is sent (F34e)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'page',
			name: 'Contact',
			components: [
				{ id: 'f', type: 'form', props: { name: s('Contact'), submit: s('Send it'), message: s('Thanks, Ana') } },
				{ id: 'e', type: 'textfield', parent: 'f', props: { label: s('Email'), kind: s('email'), required: s(true) } },
				{ id: 'm', type: 'textarea', parent: 'f', props: { label: s('Message') } },
				{ id: 'k', type: 'select', parent: 'f', props: { label: s('Topic'), options: s('Work, Play') } }
			]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const layout = ((await made.json()) as { key: string }).key;
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Forms' } })).json()) as { id: string; folder: string };
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address: '/contact/' } });
	expect(done.ok(), await done.text()).toBe(true);
	expect(((await done.json()) as { still: string[] }).still).toEqual([]);
	const info = (await (await page.request.get(`/api/sites/${site.id}`)).json()) as { pages: { forms: { name: string; fields: { name: string; kind: string; required: boolean }[] }[] }[] };
	expect(info.pages[0].forms[0].fields.map((f) => [f.name, f.kind, f.required])).toEqual([['Email', 'email', true], ['Message', 'textarea', false], ['Topic', 'select', false]]);

	// The public server stood in for: a challenge of few bits, and what's sent kept.
	const token = 'site.1.abc.sig';
	let body = '';
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		if (path === '/_form' && route.request().method() === 'GET') return route.fulfill({ json: { token, bits: 8 } });
		if (path === '/_form') {
			body = route.request().postData() ?? '';
			// Its 303 back to the page, as a page that goes on: Playwright doesn't follow a fulfilled redirect.
			return route.fulfill({ contentType: 'text/html', body: '<meta http-equiv="refresh" content="0; url=/contact/#jig-sent-f">' });
		}
		const file = `${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(file)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
	await page.goto('http://site.test/contact/');
	await expect(page.getByText('Thanks, Ana')).toBeHidden();
	// The browser asks for what's required before anything is sent.
	await page.getByRole('button', { name: 'Send it' }).click();
	expect(await page.getByRole('textbox', { name: 'Email' }).evaluate((el: HTMLInputElement) => el.validity.valueMissing)).toBe(true);
	await page.getByRole('textbox', { name: 'Email' }).fill('ana@example.org');
	await page.getByRole('textbox', { name: 'Message' }).fill('Hello there');
	await page.getByRole('combobox', { name: 'Topic' }).selectOption('Play');
	await page.getByRole('button', { name: 'Send it' }).click();
	await expect(page.getByText('Thanks, Ana')).toBeVisible({ timeout: 15_000 });
	const sent = new URLSearchParams(body);
	expect([sent.get('Email'), sent.get('Message'), sent.get('Topic'), sent.get('_jig_form'), sent.get('_jig_page'), sent.get('website')]).toEqual(['ana@example.org', 'Hello there', 'Play', 'f', '/contact/', '']);
	// Its proof: the SHA-256 of the challenge and the number starts with eight bits of zero.
	expect(sent.get('_jig_token')).toBe(token);
	expect(createHash('sha256').update(`${token}:${sent.get('_jig_nonce')}`).digest()[0]).toBe(0);
});

test('a visitor uses Tabs, an Accordion and a Carousel on a published page (F34f)', async ({ page }) => {
	const text = (id: string, parent: string, words: string) => ({ id, type: 'text', parent, props: { text: s(words) } });
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'page',
			name: 'Moves',
			components: [
				{ id: 'tb', type: 'tabs', props: { labels: s(['One', 'Two']) } },
				text('t1', 'tb', 'First tab'),
				text('t2', 'tb', 'Second tab'),
				{ id: 'ac', type: 'accordion', props: { labels: s(['Opens', 'Also']), first: s(false), several: s(false) } },
				text('a1', 'ac', 'Inside one'),
				text('a2', 'ac', 'Inside two'),
				{ id: 'cr', type: 'carousel', props: { item_width: s(400), space: s(16), buttons: s(true) } },
				...[1, 2, 3, 4, 5, 6].map((n) => text(`c${n}`, 'cr', `Slide ${n}`)),
				{ id: 'x', type: 'select', props: { label: s('Pick') } }
			]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const layout = ((await made.json()) as { key: string }).key;
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Moving' } })).json()) as { id: string; folder: string };
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address: '/moves/' } });
	expect(done.ok(), await done.text()).toBe(true);
	// Only the control does nothing there now.
	expect(((await done.json()) as { still: string[] }).still).toEqual(['Select (x)']);

	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const file = `${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(file)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
	await page.goto('http://site.test/moves/');
	await expect(page.getByText('First tab')).toBeVisible();
	await expect(page.getByText('Second tab')).toBeHidden();
	await page.getByRole('tab', { name: 'Two' }).click();
	await expect(page.getByText('Second tab')).toBeVisible();
	await expect(page.getByText('First tab')).toBeHidden();
	await expect(page.getByRole('tab', { name: 'Two' })).toHaveAttribute('aria-selected', 'true');

	await expect(page.getByText('Inside one')).toBeHidden();
	await page.getByRole('button', { name: 'Opens' }).click();
	await expect(page.getByText('Inside one')).toBeVisible();
	await page.getByRole('button', { name: 'Also' }).click();
	await expect(page.getByText('Inside two')).toBeVisible();
	await expect(page.getByText('Inside one')).toBeHidden();

	const strip = page.locator('.sc-scroll');
	await page.getByRole('button', { name: 'Next' }).click();
	await expect.poll(() => strip.evaluate((el) => el.scrollLeft)).toBeGreaterThan(0);
	await expect(page.getByRole('button', { name: 'Previous' })).toBeEnabled();
});
