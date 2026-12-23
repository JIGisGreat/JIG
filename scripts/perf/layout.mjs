/* `npm run perf -- layout`: a widget of 300 components in the Layout Editor (F20j,
   docs/editors/layout-editor/README.md): a grid of 30 cards (301 in all), each with a heading, a
   stat, a badge, progress, a text field, a select, a switch, a slider and a button. It's made
   through `/api/layouts` from the page. Then Long Widget, 1,000 texts one after another (QA-159). */

import { act, fps, frames } from './timing.mjs';
import { browse, switchArea } from './app.mjs';

const s = (value) => ({ kind: 'static', value });

function components() {
	const out = [{ id: 'grid', type: 'grid', props: { columns: s(3) } }];
	for (let i = 0; i < 30; i++) {
		const card = `card${i}`;
		const at = (id, type, props) => out.push({ id: `${id}${i}`, type, parent: card, props });
		out.push({ id: card, type: 'card', parent: 'grid', props: { title: s(`Card ${i}`) } });
		at('h', 'text', { text: s(`Heading ${i}`), size: s('lg'), weight: s('semibold') });
		at('st', 'stat', { label: s('Runs'), value: s(String(i * 7)) });
		at('b', 'badge', { text: s(i % 2 ? 'Ready' : 'Waiting') });
		at('p', 'progress', { value: s((i * 3) % 100) });
		at('tf', 'textfield', { label: s(`Name ${i}`) });
		at('se', 'select', { label: s('Choice') });
		at('sw', 'switch', { label: s('On') });
		at('sl', 'slider', { label: s('Level'), value: s(i) });
		at('bt', 'button', { label: s(`Run ${i}`) });
	}
	return out;
}

/** Big Widget saved, its number of components. */
async function seed(page) {
	const list = components();
	await page.evaluate(async (c) => {
		const r = await fetch('/api/layouts', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name: 'Big Widget', components: c }) });
		if (!r.ok) throw new Error(`POST /api/layouts: ${r.status}`);
	}, list);
	return list.length;
}

/** Long Widget (QA-159): 1,000 texts, "Item 0" to "Item 999", one after another. */
async function seedLong(page) {
	const list = [];
	for (let i = 0; i < 1000; i++) list.push({ id: `it${i}`, type: 'text', props: { text: s(`Item ${i}`) } });
	await page.evaluate(async (c) => {
		const r = await fetch('/api/layouts', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name: 'Long Widget', components: c }) });
		if (!r.ok) throw new Error(`POST /api/layouts: ${r.status}`);
	}, list);
}

const open = async (page) => {
	await browse(page, 'Browse layouts', /Big Widget/);
	await page.locator('[data-wc="bt29"]').waitFor({ state: 'attached' });
};

/** For `--profile relabel`: Big Widget open in Edit mode, a button selected, its Label's
    field ready to type at its end. */
export async function bigWidgetLabel(page) {
	await seed(page);
	await switchArea(page, 'Node Editor', 'Layout Editor');
	await open(page);
	await page.locator('[data-wc="bt7"]').click();
	const label = page.locator('.cp').getByRole('textbox', { name: 'Label' }).first();
	await label.click();
	await page.keyboard.press('End');
	return label;
}

export async function layout({ page }) {
	const n = await seed(page);
	await act(page, 'switch area to Layout Editor', () => switchArea(page, 'Node Editor', 'Layout Editor'));
	const canvas = page.locator('.wv').first();
	await act(page, `open Big Widget (${n} components)`, () => open(page));
	console.log(`  components drawn: ${await page.locator('[data-wc]').count()} of ${n}`);

	const edit = page.getByRole('toolbar', { name: 'Layout Editor header' }).first().getByRole('button', { name: 'Edit', exact: true });
	await act(page, 'Edit mode off (the controls work)', () => edit.click());
	await act(page, 'Edit mode on', () => edit.click());
	await act(page, 'select a component', () => page.locator('[data-wc="tf4"]').click());
	await act(page, 'select another', () => page.locator('[data-wc="bt7"]').click());

	const label = page.locator('.cp').getByRole('textbox', { name: 'Label' }).first();
	await label.click();
	await page.keyboard.press('End');
	// The change is drawn once typing settles, an undo step.
	const button = page.locator('[data-wc="bt7"]');
	await act(page, 'type in a Label (10 keys, until drawn)', async () => {
		await label.pressSequentially(' go faster');
		await button.getByText('Run 7 go faster').waitFor();
	});
	await act(page, 'undo it', async () => {
		await canvas.hover();
		await page.keyboard.press('Control+z');
		await button.getByText('Run 7', { exact: true }).waitFor();
	});

	const box = await canvas.boundingBox();
	await fps(page, 'scroll the widget 40 steps', async () => {
		await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
		for (let i = 0; i < 40; i++) {
			await page.mouse.wheel(0, i < 20 ? 120 : -120);
			await frames(page);
		}
	});

	await seedLong(page);
	await act(page, 'open Long Widget (1,000 components)', async () => {
		await browse(page, 'Browse layouts', /Long Widget/);
		await page.locator('[data-wc="it999"]').waitFor({ state: 'attached' });
	});
	await act(page, 'select a component', () => page.locator('[data-wc="it3"]').click());

	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Layout Editor', 'Node Editor'));
}
