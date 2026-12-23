/* `npm run perf`'s measurements of the library and the Resource Manager: the engine's requests
   that read every prompt, skill and resource, and the manager's list and thumbnails with every
   resource in them. */

import { authorization } from '../scratch-env.mjs';
import { act, fps, median } from './timing.mjs';
import { switchArea } from './app.mjs';

/** The engine's requests that read every prompt and skill. */
export async function library({ engine }) {
	const time = async (method, path, body) => {
		const t = performance.now();
		const res = await fetch(engine + path, { method, headers: { 'content-type': 'application/json', ...authorization(engine) }, body: body && JSON.stringify(body) });
		if (!res.ok) throw new Error(`${method} ${path}: ${res.status}`);
		await res.text();
		return performance.now() - t;
	};
	let n = 0;
	await median('new prompt (300 prompts)', 7, () => time('POST', '/api/prompts', { name: `Timed ${n++}`, template: 'Hi' }));
	await median('new skill (300 skills)', 7, () => time('POST', '/api/skills', { name: `Timed ${n++}`, description: '', instructions: 'Hi' }));
	await median('list assets', 7, () => time('GET', '/api/assets'));
}

/** The Resource Manager's list, with each resource's users. */
export async function resources({ engine }) {
	const time = async () => {
		const t = performance.now();
		const res = await fetch(engine + '/api/resources', { headers: authorization(engine) });
		if (!res.ok) throw new Error(`GET /api/resources: ${res.status}`);
		await res.text();
		return performance.now() - t;
	};
	await median('list resources (300 workflows, prompts, skills)', 7, time);
}

/** The Resource Manager's list with every resource, its columns fitted and dragged (E17), and a kind hidden and shown (E18). */
export async function columns({ page }) {
	await act(page, 'switch area to Resource Manager', () => switchArea(page, 'Node Editor', 'Resource Manager'));
	const list = page.getByRole('listbox', { name: 'Resources' });
	await act(page, 'show as a list (900 resources)', async () => {
		await page.locator('label[data-tooltip="List"]').first().click();
		await list.waitFor();
	});
	const edge = list.locator('[data-column-edge]').first();
	await act(page, 'fit a column (double-click its edge)', () => edge.dblclick());
	await act(page, 'Fit Column Widths', async () => {
		await page.getByRole('button', { name: 'Type', exact: true }).click({ button: 'right' });
		await page.getByRole('menuitem', { name: 'Fit Column Widths' }).click();
	});
	const at = await edge.boundingBox();
	const y = at.y + at.height / 2;
	await page.mouse.move(at.x + at.width / 2, y);
	await page.mouse.down();
	await fps(page, 'drag a column’s edge', async () => {
		for (let i = 1; i <= 30; i++) await page.mouse.move(at.x - i * 4, y);
	});
	await act(page, 'let go of the edge', () => page.mouse.up());
	const header = page.getByRole('toolbar', { name: 'Resource Manager header' }).first();
	await header.getByRole('button', { name: 'Filter', exact: true }).click();
	const panel = page.getByRole('dialog', { name: 'Filter' });
	await act(page, 'hide a kind (Prompts, 300)', () => panel.getByText('Prompts', { exact: true }).click());
	await act(page, 'show it again', () => panel.getByText('Prompts', { exact: true }).click());
	await page.keyboard.press('Escape');
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Resource Manager', 'Node Editor'));
}

/** The Resource Manager's thumbnails with every resource, at each end of the header's slider (E20). */
export async function thumbnails({ page }) {
	await act(page, 'switch area to Resource Manager', () => switchArea(page, 'Node Editor', 'Resource Manager'));
	// Shown as thumbnails, whatever `columns` left it as.
	await page.locator('label[data-tooltip="Thumbnails"]').first().click();
	await page.getByRole('listbox', { name: 'Resources' }).waitFor();
	const slider = page.getByRole('toolbar', { name: 'Resource Manager header' }).first().getByRole('slider', { name: 'Thumbnail size' });
	for (const [i, size] of [[0, 16], [4, 256], [2, 64]]) {
		await act(page, `thumbnails at ${size} px (900 resources)`, () => slider.fill(String(i)));
	}
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Resource Manager', 'Node Editor'));
}
