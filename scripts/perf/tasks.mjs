/* `npm run perf -- tasks`: the Tasks editor with 500 tasks, then 3,000 and 10,000, made in one
   request each, and a task renamed among 10,000 (QA-155), then 50 and 500 renamed at once, one moved and one
   deleted (H190), and one made at the top (H196); then the board of the 10,000, its longest column
   scrolled to its end, and a card dragged to another column from its top and from its end (H193). */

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
	// One made by another window, at the top (H196).
	await act(page, 'make a task at the top', () =>
		page.evaluate(async (before) => {
			const r = await fetch('/api/tasks', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ title: 'Made', before }) });
			if (!r.ok) throw new Error(`POST /api/tasks: ${r.status}`);
		}, ids[0]).then(() => page.locator('.tr-row').first().getByText('Made', { exact: true }).waitFor())
	);
	await board(page);
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Tasks', 'Node Editor'));
}

/** The longest column's cards (To Do's) scrolled to `to` (a fraction of the way down). */
export const scrollColumn = (page, to) =>
	page.evaluate((to) => {
		const cards = [...document.querySelectorAll('.kk-cards')].sort((a, b) => b.scrollHeight - a.scrollHeight)[0];
		cards.scrollTop = (cards.scrollHeight - cards.clientHeight) * to;
		cards.dispatchEvent(new Event('scroll'));
	}, to);

/** The board of the 10,000 (H193): shown, its longest column scrolled, and cards dragged to Doing. */
async function board(page) {
	const header = page.getByRole('toolbar', { name: 'Tasks header' });
	await act(page, 'show the board (10,000 tasks)', async () => {
		await header.getByText('Board', { exact: true }).click();
		await page.locator('.kc-root').first().waitFor();
	});
	console.log(`  cards drawn: ${await page.locator('.kc-root').count()}`);
	const doing = page.getByRole('list', { name: 'Doing' });
	const todo = page.getByRole('list', { name: 'To Do' });
	await act(page, 'drag the top card to Doing', async () => {
		await todo.locator('.kc-root').first().dragTo(doing);
		await doing.locator('.kc-root').first().waitFor();
	});
	await act(page, 'scroll a column halfway', () => scrollColumn(page, 0.5));
	await act(page, 'scroll a column to its end', () => scrollColumn(page, 1));
	await act(page, 'drag its last card to Doing', async () => {
		await todo.locator('.kc-root').last().dragTo(doing);
		await doing.locator('.kc-root').nth(1).waitFor();
	});
	await act(page, 'show the list again', () => header.locator('label.sc-item', { hasText: 'List' }).click());
}

/** The Tasks editor's actions to profile (`profile.mjs`). */
export const TASK_ACTIONS = {
	tasks: { seeds: ['tasks'], ready: async () => {}, act: (page) => switchArea(page, 'Node Editor', 'Tasks') },
	/** A task renamed among 10,000 by another window, the Tasks editor following it (H190). */
	taskrename: {
		seeds: ['tasks'],
		ready: async (page) => {
			await switchArea(page, 'Node Editor', 'Tasks');
			await made(page, 9500, 10000);
			page.__task = await page.evaluate(async () => (await (await fetch('/api/tasks')).json()).lists[0].tasks[5].id);
			await page.waitForTimeout(1000);
		},
		act: async (page) => {
			await changed(page, [{ id: page.__task, title: 'Renamed' }]);
			await page.getByText('Renamed', { exact: true }).first().waitFor();
		}
	},
	/** The Tasks board shown with 10,000 tasks (H193). */
	taskboard: {
		seeds: ['tasks'],
		ready: async (page) => {
			await switchArea(page, 'Node Editor', 'Tasks');
			await made(page, 9500, 10000);
			await page.waitForTimeout(1000);
		},
		act: async (page) => {
			await page.getByRole('toolbar', { name: 'Tasks header' }).getByText('Board', { exact: true }).click();
			await page.locator('.kc-root').first().waitFor();
		}
	}
};
