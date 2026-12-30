/* `npm run perf -- tasks`: the Tasks editor with 500 tasks, then 3,000 and 10,000, made in one
   request each, and a task renamed among 10,000 (QA-155), then 50 and 500 renamed at once, one moved and one
   deleted (H190). */

import { act } from './timing.mjs';
import { switchArea } from './app.mjs';

/** `n` more tasks in the Inbox in one request, until the Tasks list counts `total`. */
export async function made(page, n, total) {
	await page.evaluate(async (n) => {
		const made = Array.from({ length: n }, (_, i) => ({ title: `More task ${i}` }));
		const r = await fetch('/api/tasks', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(made) });
		if (!r.ok) throw new Error(`POST /api/tasks: ${r.status}`);
	}, n);
	await page.waitForFunction((total) => [...document.querySelectorAll('.tr-count')].some((c) => Number(c.textContent) >= total), total);
}

/** Changes made by another window, as a script's request makes them: the editor follows the
    engine's announcement. */
export async function changed(page, each) {
	await page.evaluate(async (each) => {
		const r = await fetch('/api/tasks', { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify(each) });
		if (!r.ok) throw new Error(`PATCH /api/tasks: ${r.status}`);
	}, each);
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
	const ids = await page.evaluate(async () => (await (await fetch('/api/tasks')).json()).lists[0].tasks.map((x) => x.id));
	await act(page, 'rename a task (of 10,000)', () =>
		changed(page, [{ id: ids[5], title: 'Renamed' }]).then(() => page.getByText('Renamed', { exact: true }).first().waitFor())
	);
	// Changed in place in one request: 50 (H190), and 500.
	await act(page, 'rename 50 tasks in one request', () =>
		changed(page, ids.slice(0, 50).map((id, i) => ({ id, title: `Batch ${i}` }))).then(() => page.getByText('Batch 0', { exact: true }).first().waitFor())
	);
	await act(page, 'rename 500 tasks in one request', () =>
		changed(page, ids.slice(0, 500).map((id, i) => ({ id, title: `Many ${i}` }))).then(() => page.getByText('Many 0', { exact: true }).first().waitFor())
	);
	// What changes the order: a task moved to the top, and one deleted.
	await act(page, 'move a task to the top', () =>
		changed(page, [{ id: ids[20], before: ids[0] }]).then(() => page.locator('.tr-row').first().getByText('Many 20', { exact: true }).waitFor())
	);
	await act(page, 'delete a task', () =>
		page.evaluate(async (id) => {
			const r = await fetch('/api/tasks', { method: 'DELETE', headers: { 'content-type': 'application/json' }, body: JSON.stringify([id]) });
			if (!r.ok) throw new Error(`DELETE /api/tasks: ${r.status}`);
		}, ids[20]).then(() => page.getByText('Many 20', { exact: true }).waitFor({ state: 'detached' }))
	);
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Tasks', 'Node Editor'));
}
