/* `npm run perf -- tasks`: the Tasks editor with 500 tasks, then 3,000 and 10,000, made in one
   request each, and a task renamed among 10,000 (QA-155). */

import { act } from './timing.mjs';
import { switchArea } from './app.mjs';

/** `n` more tasks in the Inbox in one request, until the Tasks list counts `total`. */
async function made(page, n, total) {
	await page.evaluate(async (n) => {
		const made = Array.from({ length: n }, (_, i) => ({ title: `More task ${i}` }));
		const r = await fetch('/api/tasks', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(made) });
		if (!r.ok) throw new Error(`POST /api/tasks: ${r.status}`);
	}, n);
	await page.waitForFunction((total) => [...document.querySelectorAll('.tr-count')].some((c) => Number(c.textContent) >= total), total);
}

export async function tasks({ page }) {
	await act(page, 'switch area to Tasks (500 tasks)', () => switchArea(page, 'Node Editor', 'Tasks'));
	// 2,500 more in one request (QA-155), and selecting one of the 3,000.
	await act(page, 'make 2,500 more in one request', () => made(page, 2500, 3000));
	await act(page, 'select a task (of 3,000)', () => page.locator('.tr-row').nth(5).click());
	await act(page, 'select another', () => page.locator('.tr-row').nth(8).click());
	// 7,000 more, 10,000 in the Inbox, and one changed there by its title (QA-155).
	await act(page, 'make 7,000 more in one request', () => made(page, 7000, 10000));
	await act(page, 'select a task (of 10,000)', () => page.locator('.tr-row').nth(5).click());
	await act(page, 'select another', () => page.locator('.tr-row').nth(8).click());
	const id = await page.evaluate(async () => (await (await fetch('/api/tasks')).json()).lists[0].tasks[5].id);
	await act(page, 'rename a task (of 10,000)', () =>
		page.evaluate(async (id) => {
			const r = await fetch(`/api/tasks/${id}`, { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ title: 'Renamed' }) });
			if (!r.ok) throw new Error(`PATCH /api/tasks: ${r.status}`);
		}, id).then(() => page.getByText('Renamed', { exact: true }).first().waitFor())
	);
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Tasks', 'Node Editor'));
}
