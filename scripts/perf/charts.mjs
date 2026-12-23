/* `npm run perf -- charts`: a chat of 50 replies, each with a `chart` fence
   (docs/graph/charts.md#in-markdown), each chart an ECharts instance of its own. Times opening
   it (the latest 40 messages drawn, so 20 charts), scrolling up until all 50 are drawn, the theme
   switched with all 50 (each reading its colours again), and scrolling past them. Made through
   `/api/chats` from the page. */

import { act, fps, frames } from './timing.mjs';
import { browse, switchArea } from './app.mjs';

const N = 50;

/** A reply's chart: two series of twelve months, a title and a legend. */
const option = (i) => ({
	title: { text: `Chart ${i}` },
	legend: { top: 0 },
	dataset: { source: Array.from({ length: 12 }, (_, m) => ({ Month: `M${m + 1}`, Sales: 100 + ((i * 7 + m * 13) % 90), Costs: 60 + ((i * 5 + m * 11) % 50) })) },
	xAxis: { type: 'category' },
	yAxis: { type: 'value' },
	series: [{ type: i % 2 ? 'line' : 'bar' }, { type: i % 2 ? 'line' : 'bar' }]
});

async function seed(page) {
	const replies = Array.from({ length: N }, (_, i) => `Chart ${i}, by month:\n\n\`\`\`chart\n${JSON.stringify(option(i))}\n\`\`\`\n\nSales led every month.`);
	await page.evaluate(async (replies) => {
		const post = async (path, body) => {
			const r = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
			if (!r.ok) throw new Error(`POST ${path}: ${r.status} ${await r.text()}`);
			return r.json();
		};
		const made = await post('/api/chats', { agent: 'assistant', title: 'Chart chat' });
		const id = made.id ?? made.chat?.id;
		for (const [i, content] of replies.entries()) {
			await post(`/api/chats/${id}/messages`, { role: 'user', content: `Question ${i}: how were sales?` });
			await post(`/api/chats/${id}/messages`, { role: 'assistant', content });
		}
	}, replies);
}

/** Until `n` charts are drawn. */
const drawn = (page, n) => page.waitForFunction((n) => document.querySelectorAll('.md-chart canvas').length >= n, n);

export async function charts({ page }) {
	await seed(page);
	await act(page, 'switch area to Chat', () => switchArea(page, 'Node Editor', 'Chat'));
	await act(page, 'open Chart chat (20 of 50 charts drawn)', async () => {
		await browse(page, 'Browse chats', /Chart chat/);
		await drawn(page, 20);
	});
	const box = await page.locator('.ce-scroll').boundingBox();
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	await act(page, 'scroll to the top (all 50 drawn)', async () => {
		while ((await page.locator('.md-chart canvas').count()) < N) {
			await page.locator('.ce-scroll').evaluate((el) => el.scrollTo({ top: 0 }));
			await page.mouse.wheel(0, -120);
			await frames(page);
		}
	});
	const theme = (name) => page.evaluate((name) => document.documentElement.setAttribute('data-theme', name), name);
	for (const name of ['light', 'dark', 'light']) await act(page, `theme ${name} (${N} charts read their colours)`, () => theme(name));
	await page.evaluate(() => document.documentElement.removeAttribute('data-theme'));
	await fps(page, `scroll down 60 steps past ${N} charts`, async () => {
		for (let i = 0; i < 60; i++) {
			await page.mouse.wheel(0, 240);
			await frames(page);
		}
	});
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Chat', 'Node Editor'));
}
