/* A widget's outputs and events
   (docs/editors/layout-editor/interface-and-bindings.md#its-interface): added in the Layout tab, an
   output bound to a control and an event to a button's Press, saved with the widget; and removing
   the button unsets the event, which stays (F21a). */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

test('an output bound to a control and an event to a button are saved with the widget (F21a)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: {
			name: 'Search Box',
			components: [
				{ id: 'q', type: 'textfield', props: { label: s('Query') } },
				{ id: 'go', type: 'button', props: { label: s('Search') } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Search Box', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Layout Editor header' });
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout' }).click();
	const tab = page.locator('.wp');

	// An output, opened and bound to the Query field.
	await tab.getByRole('button', { name: 'Add Output' }).click();
	await tab.getByText('Output (String)', { exact: true }).click();
	await tab.getByRole('button', { name: 'Where Gives comes from' }).click();
	await page.getByRole('menuitem', { name: 'Control' }).click();
	await tab.getByRole('combobox', { name: /^Gives/ }).click();
	await page.getByRole('option', { name: 'Query (Text Field)' }).click();

	// An event, on the Search button's Press.
	await tab.getByRole('button', { name: 'Add Event' }).click();
	await tab.getByText('Event', { exact: true }).click();
	await tab.getByRole('combobox', { name: /^When/ }).click();
	await page.getByRole('option', { name: 'Search › Press' }).click();

	await header.getByRole('button', { name: 'Save', exact: true }).click();
	const saved = async () => {
		const all = (await (await page.request.get('/api/layouts')).json()) as { layouts: { name: string; outputs: { value: unknown }[]; events: { component: string | null; event: string | null }[] }[] };
		const w = all.layouts.find((x) => x.name === 'Search Box');
		return { outputs: w?.outputs.map((o) => o.value), events: w?.events.map((e) => [e.component, e.event]) };
	};
	await expect.poll(saved).toEqual({ outputs: [{ kind: 'control', component: 'q' }], events: [['go', 'press']] });

	// Removing the button unsets the event, which stays.
	const tree = page.getByRole('tree', { name: 'Components' });
	await tree.getByRole('treeitem', { name: /^Button/ }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: /^Delete|^Remove/ }).first().click();
	await header.getByRole('button', { name: 'Save', exact: true }).click();
	await expect.poll(saved).toEqual({ outputs: [{ kind: 'control', component: 'q' }], events: [[null, null]] });
});
