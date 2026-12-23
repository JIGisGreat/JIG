/* The design system's other controls in a widget (docs/editors/layout-editor/layout-document.md):
   an Icon Button named by its tooltip, a Button Group and a Split Button holding the label pressed,
   Search and Colour, and a Stepper and Pagination holding a number, each beside a Text showing
   what it holds (F20j). */

import { expect, openLayout, test } from './fixtures.ts';

test('the buttons hold what was pressed, the steps and pages a number (F20j)', async ({ page }) => {
	const s = (value: unknown) => ({ kind: 'static', value });
	const controls: [string, string, Record<string, unknown>][] = [
		['ib', 'iconbutton', { icon: s('lucide:refresh-cw'), label: s('Refresh') }],
		['bg', 'buttongroup', { options: s('Back, Next') }],
		['sb', 'splitbutton', { label: s('Run'), options: s(['Run All', { label: 'Run Again', icon: 'lucide:repeat' }]) }],
		['se', 'search', { placeholder: s('Find a song') }],
		['co', 'colour', { label: s('Tint'), value: s('#112233') }],
		['st', 'stepper', { steps: s('Choose, Check, Send') }],
		['pg', 'pagination', { pages: s(12) }]
	];
	await page.request.post('/api/layouts', {
		data: {
			name: 'Actions',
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
	await page.getByRole('menuitem', { name: 'Actions', exact: true }).click();
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Edit', exact: true }).click();

	const shows = (id: string) => page.locator(`[data-wc="${id}_v"]`);
	const at = (id: string) => page.locator(`[data-wc="${id}"]`);

	await expect(at('ib').getByRole('button', { name: 'Refresh' })).toBeVisible();

	await at('bg').getByRole('button', { name: 'Next' }).click();
	await expect(shows('bg')).toHaveText('Next');

	await at('sb').getByRole('button', { name: 'Run', exact: true }).click();
	await expect(shows('sb')).toHaveText('Run');
	await at('sb').getByRole('button', { name: 'More actions' }).click();
	await page.getByRole('menuitem', { name: 'Run Again' }).click();
	await expect(shows('sb')).toHaveText('Run Again');

	await at('se').getByRole('searchbox').fill('blue');
	await expect(shows('se')).toHaveText('blue');

	await expect(shows('co')).toHaveText('#112233');
	const hex = at('co').getByRole('textbox');
	await hex.fill('#445566');
	await hex.press('Enter');
	await expect(shows('co')).toHaveText('#445566');

	await expect(shows('st')).toHaveText('1');
	await at('st').getByRole('button', { name: 'Check' }).click();
	await expect(shows('st')).toHaveText('2');
	await expect(at('st').getByRole('button', { name: 'Check' })).toHaveAttribute('aria-current', 'step');

	await at('pg').getByRole('button', { name: 'Page 3' }).click();
	await expect(shows('pg')).toHaveText('3');
	await at('pg').getByRole('button', { name: 'Last page' }).click();
	await expect(shows('pg')).toHaveText('12');
});
