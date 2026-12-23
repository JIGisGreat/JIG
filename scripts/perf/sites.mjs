/* The Sites editor's long lists (E136): a site with 300 draft Pages, 500 posts and 100 web
   templates, its views switched between, its Pages scrolled to their end and stepped through.
   Its Pages are a tree four levels deep (E139): folded and shown, searched, and a branch of 21
   published and moved by its top. */

import { engineCall as call } from '../scratch-env.mjs';
import { switchArea } from './app.mjs';
import { act, fps, frames } from './timing.mjs';

/** Big Site: 300 draft Pages, four at the top and each with four under it, four levels deep; 500
    draft posts, and 100 web templates besides its Post Template. */
export async function sitesSeed(engine) {
	const template = (name) => call(engine, 'POST', '/api/layouts', { type: 'web_template', name, components: [] });
	const post = await template('Post');
	const site = await call(engine, 'POST', '/api/sites', { name: 'Big Site', template: post.key });
	for (let i = 0; i < 100; i++) await template(`Template ${String(i).padStart(3, '0')}`);
	const pages = [];
	for (let i = 0; i < 300; i++) {
		const parent = i < 4 ? '' : pages[Math.floor(i / 4) - 1];
		pages.push((await call(engine, 'POST', `/api/sites/${site.id}/pages/new`, { name: `Page ${String(i).padStart(3, '0')}`, parent })).layout);
	}
	for (let i = 0; i < 500; i++) await call(engine, 'POST', '/api/database/records', { table: site.posts, data: { title: `Post ${String(i).padStart(3, '0')}`, body: 'Words', status: 'draft' } });
	return 'Big Site: 300 Pages in a tree four deep, 500 posts, 101 web templates';
}

/** The list's options drawn now. */
const drawn = (page) => page.getByRole('region', { name: 'Pages and posts', exact: true }).locator('[role="option"]').count();

/** A view chosen from the toolbar, and its list drawn. */
async function view(page, name) {
	const tab = page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: new RegExp(`^${name}`) });
	await tab.click();
	await page.waitForFunction((n) => {
		const t = [...document.querySelectorAll('[role="tablist"][aria-label="Views"] [role="tab"]')].find((e) => e.textContent?.trim().startsWith(n));
		return t?.getAttribute('aria-selected') === 'true' && document.querySelectorAll('.se-main [role="option"]').length > 0;
	}, name);
}

/** An area switched to the Sites editor, showing Big Site's Pages. */
export async function sitesShown(page) {
	await switchArea(page, 'Node Editor', 'Sites');
	await page.waitForFunction(() => document.querySelectorAll('.se-main [role="option"]').length > 0);
}

export { view as siteView };

export async function sites({ page }) {
	await act(page, 'switch area to Sites (300 Pages)', () => sitesShown(page));
	console.log(`  rows drawn: ${await drawn(page)}`);
	await act(page, 'Pages to Posts (500 posts)', () => view(page, 'Posts'));
	console.log(`  rows drawn: ${await drawn(page)}`);
	await act(page, 'Posts to Templates (101)', () => view(page, 'Templates'));
	await act(page, 'Templates to Pages', () => view(page, 'Pages'));
	await act(page, 'Pages to Posts again', () => view(page, 'Posts'));
	const list = page.locator('.se-main').first();
	const box = await list.boundingBox();
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	await fps(page, 'scroll Posts to their end', async () => {
		for (let i = 0; i < 40; i++) {
			await page.mouse.wheel(0, 600);
			await frames(page);
		}
	});
	console.log(`  rows drawn: ${await drawn(page)}`);
	await page.locator('.se-main [role="option"]').last().click();
	await act(page, 'K twenty times', async () => {
		for (let i = 0; i < 20; i++) {
			await page.keyboard.press('k');
			await frames(page);
		}
	});
	await subpages(page);
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Sites', 'Node Editor'));
}

/** The Pages tree (E139): folding a top Page of 74 and showing it again, a search for a Page three
    levels down, and a branch of 21 Pages published, then moved by its top, timed by the engine. */
async function subpages(page) {
	await view(page, 'Pages');
	// Back to the top of the list, scrolled to its end in Posts.
	await page.locator('.se-main [role="option"]').first().evaluate((r) => {
		for (let at = r.parentElement; at; at = at.parentElement) if (at.scrollHeight > at.clientHeight) at.scrollTop = 0;
	});
	await page.waitForFunction(() => [...document.querySelectorAll('.se-main [role="option"]')].some((r) => r.textContent?.includes('Page 000')));
	const rows = page.locator('.se-main [role="option"]');
	const first = rows.filter({ hasText: 'Page 000' }).first();
	await act(page, 'fold Page 000 (74 under it)', () => first.locator('.ta-button').click());
	await act(page, 'show it again', () => first.locator('.ta-button').click());
	const search = page.locator('.se-search input');
	await act(page, 'search a Page three levels down', async () => {
		await search.fill('Page 299');
		await page.waitForFunction(() => document.querySelectorAll('.se-main [role="option"]').length === 4);
	});
	await search.fill('');
	// Asked from the page, as the editor asks: the engine takes changes only from its own pages.
	const ask = (method, path, data) =>
		page.evaluate(async ([m, p, d]) => {
			const res = await fetch(p, { method: m, headers: { 'content-type': 'application/json' }, body: d ? JSON.stringify(d) : undefined });
			if (!res.ok) throw new Error(`${m} ${p}: ${res.status} ${await res.text()}`);
			return res.json();
		}, [method, path, data]);
	const { sites } = await ask('GET', '/api/sites');
	const site = sites[0];
	const branch = (top) => {
		const out = [];
		const stack = [top];
		while (stack.length) {
			const k = stack.pop();
			out.push(k);
			stack.push(...Object.entries(site.parents).filter(([, p]) => p === k).map(([c]) => c));
		}
		return out;
	};
	const where = new Map(site.drafts.map((d) => [d.layout, d]));
	const top = site.drafts.find((d) => d.title === 'Page 004').layout;
	const timed = async (name, fn) => {
		const t = performance.now();
		await fn();
		console.log(`  ${name.padEnd(44)} engine ${(performance.now() - t).toFixed(0).padStart(5)} ms`);
	};
	const them = branch(top);
	await timed(`publish a branch of ${them.length} Pages`, async () => {
		for (const k of them) await ask('POST', `/api/sites/${site.id}/pages`, { layout: k, address: where.get(k).address });
	});
	await timed('Get Site, 300 Pages in a tree', () => ask('GET', `/api/sites/${site.id}`));
	await timed(`move its top, ${them.length - 1} following`, () => ask('POST', `/api/sites/${site.id}/pages/move`, { address: where.get(top).address, to: '/moved/' }));
	await act(page, 'the list after the move', () => page.waitForFunction(() => [...document.querySelectorAll('.se-main [role="option"]')].some((r) => r.textContent?.includes('/moved/'))));
}
