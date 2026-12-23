/* A widget's controls (docs/editors/layout-editor/layout-document.md): each holds a value that
   bindings read, here a Text beside it showing what it holds (E50). */

import { expect, openLayout, test } from './fixtures.ts';

test('each control holds a value that bindings read (E50)', async ({ page }) => {
	const s = (value: unknown) => ({ kind: 'static', value });
	const controls: [string, string, Record<string, unknown>][] = [
		['pw', 'password', {}],
		['code', 'code', { length: s(4), value: s('9') }],
		['phone', 'phone', { country: s('CA') }],
		['counter', 'counter', {}],
		['slider', 'slider', { value: s(50) }],
		['range', 'range', { value: s('20, 80') }],
		['rating', 'rating', {}],
		['checks', 'checkboxes', {}],
		['choice', 'choice', {}],
		['segments', 'choice', { style: s('segments') }],
		['stacked', 'choice', { style: s('segments'), segments_direction: s('vertical') }],
		['multi', 'multiselect', {}],
		['tags', 'tags', {}],
		['time', 'time', { value: s('09:30') }]
	];
	await page.request.post('/api/layouts', {
		data: {
			name: 'Controls',
			components: controls.flatMap(([id, type, props]) => [
				{ id, type, props },
				{ id: `${id}_v`, type: 'text', props: { text: { kind: 'control', component: id } } }
			])
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Controls' }).click();
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Edit', exact: true }).click();

	const shows = (id: string) => page.locator(`[data-wc="${id}_v"]`);
	const at = (id: string) => page.locator(`[data-wc="${id}"]`);

	// Where they start: lists as lists, a code in its cells.
	await expect(shows('range')).toHaveText('[20,80]');
	await expect(shows('time')).toHaveText('09:30');
	await expect(shows('slider')).toHaveText('50');
	await expect(at('code').locator('input').first()).toHaveValue('9');

	await at('pw').locator('input').fill('hunter2');
	await expect(shows('pw')).toHaveText('hunter2');
	await expect(at('pw').locator('input')).toHaveAttribute('type', 'password');

	await at('code').locator('input').first().click();
	await page.keyboard.type('1234');
	await expect(shows('code')).toHaveText('1234');

	await at('phone').locator('input[type="tel"]').fill('5551234');
	await expect(shows('phone')).toHaveText('+15551234');

	await at('counter').getByRole('button', { name: 'Increment' }).click();
	await expect(shows('counter')).toHaveText('1');

	await at('slider').locator('input[type="range"]').focus();
	await page.keyboard.press('ArrowRight');
	await expect(shows('slider')).toHaveText('51');

	await at('rating').getByRole('button', { name: '4 out of 5 stars' }).click();
	await expect(shows('rating')).toHaveText('4');

	await at('checks').getByText('Two').click();
	await at('checks').getByText('Three').click();
	await expect(shows('checks')).toHaveText('["Two","Three"]');

	await at('choice').getByText('Three').click();
	await expect(shows('choice')).toHaveText('Three');
	await at('segments').getByText('Two').click();
	await expect(shows('segments')).toHaveText('Two');

	// Segments across by default, and down when asked (E98).
	const spot = async (id: string, name: string) => (await at(id).getByText(name).boundingBox())!;
	const [across_one, across_two] = [await spot('segments', 'One'), await spot('segments', 'Two')];
	expect(across_two.x).toBeGreaterThan(across_one.x + across_one.width / 2);
	expect(Math.abs(across_two.y - across_one.y)).toBeLessThan(2);
	const [down_one, down_two] = [await spot('stacked', 'One'), await spot('stacked', 'Two')];
	expect(down_two.y).toBeGreaterThan(down_one.y + down_one.height / 2);
	await at('stacked').getByText('Two').click();
	await expect(shows('stacked')).toHaveText('Two');

	await at('multi').getByRole('combobox').click();
	await page.getByRole('option', { name: 'One' }).click();
	await expect(shows('multi')).toHaveText('["One"]');
	await page.keyboard.press('Escape');

	await at('tags').locator('input').fill('red');
	await page.keyboard.press('Enter');
	await expect(shows('tags')).toHaveText('["red"]');

	await at('time').locator('input').fill('5:15 pm');
	await page.keyboard.press('Enter');
	await expect(shows('time')).toHaveText('17:15');
});
