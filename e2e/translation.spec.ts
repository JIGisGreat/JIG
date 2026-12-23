/* Translation's language (docs/architecture/i18n/language.md#the-language): Automatic formats dates
   in the browser's locale while the text stays English (Canada) without a catalogue for it, and
   choosing English (Canada) formats them as Canada does, kept with the layout. The pseudo-language,
   offered here as while developing, shows what's wrapped in brackets, and its right-to-left twin
   mirrors the layout. */

import type { Locator, Page } from '@playwright/test';
import { pseudo } from '../src/lib/i18n/translate.ts';
import { addNode, expect, openLayout, overCanvas, signedOutHere, test } from './fixtures.ts';

test.use({ locale: 'de-DE' });

/** Open Create Task's calendar and return it. */
async function calendar(page: Page) {
	const node = page.locator('.svelte-flow__node').filter({ hasText: 'Create Task' });
	await node.getByRole('button', { name: 'Choose Due', exact: true }).click();
	return page.getByRole('dialog', { name: 'Date picker' });
}

test("the language's locale formats dates, Automatic the browser's, and it's kept with the layout (F6b)", async ({ page, request }) => {
	await openLayout(page);
	await addNode(page, 'Create Task');
	const due = page.locator('.svelte-flow__node').filter({ hasText: 'Create Task' }).getByRole('textbox', { name: 'Due' });
	await due.fill('2026-10-06');

	// Automatic: no German catalogue, so English text, but Germany's dates and week.
	let picker = await calendar(page);
	await expect(picker).toContainText('Oktober 2026');
	await expect(picker.locator('.cm-weekday').first()).toHaveText('Mo');
	await page.keyboard.press('Escape');
	await expect(page.locator('html')).toHaveAttribute('lang', 'en-CA');

	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Interface', exact: true }).click();
	const language = page.getByRole('combobox', { name: 'Language' });
	await expect(language).toContainText('Automatic');
	await expect(page.getByText('Now English (Canada)')).toBeVisible();
	// Nothing to translate, so what's translated is greyed.
	for (const name of ['Tooltips', 'Interface', 'Messages', 'New Data']) await expect(page.getByRole('checkbox', { name, exact: true })).toBeDisabled();

	await language.click();
	await page.getByRole('option', { name: 'English (Canada)', exact: true }).click();
	await expect(language).toContainText('English (Canada)');
	await expect.poll(async () => (await (await request.get('/api/layout')).json()).interface?.language).toBe('en-CA');

	await page.getByRole('button', { name: 'Editor type: Preferences' }).click();
	await page.getByRole('menuitem', { name: 'Node Editor', exact: true }).click();
	picker = await calendar(page);
	await expect(picker).toContainText('October 2026');
	await expect(picker.locator('.cm-weekday').first()).toHaveText('Sun');
});

/** Choose a pseudo-language in Preferences, which the middle area is left showing. */
async function choosePseudo(page: Page, name = 'Pseudo-language') {
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Interface', exact: true }).click();
	await page.getByRole('combobox', { name: 'Language' }).click();
	await page.getByRole('option', { name, exact: true }).click();
}

const named = (key: string, values: Record<string, string>) =>
	Object.entries(values).reduce((s, [k, v]) => s.replace(`{${k}}`, v), pseudo(key));

test('the pseudo-language shows the wrapped text accented and bracketed (F6c)', async ({ page }) => {
	await openLayout(page);
	await choosePseudo(page);

	await expect(page.locator('html')).toHaveAttribute('lang', 'qps-ploc');
	await expect(page.getByRole('combobox', { name: pseudo('Language'), exact: true })).toContainText('Pseudo-language');
	// Something to translate now, so what's translated can be chosen.
	for (const name of ['Tooltips', 'Interface', 'Messages', 'New Data']) await expect(page.getByRole('checkbox', { name: pseudo(name), exact: true })).toBeEnabled();
	// Turning the interface off shows its English again.
	await page.getByRole('tabpanel').getByText(pseudo('Interface'), { exact: true }).click();
	await expect(page.getByRole('combobox', { name: 'Language', exact: true })).toBeVisible();
});

test("the components' own text is wrapped, a value filled into it as it is (F6d)", async ({ page }) => {
	await openLayout(page);
	await choosePseudo(page);
	// The window's own text is wrapped too (F6e), the editor's name filled in as it's shown.
	await page.getByRole('button', { name: pseudo('Editor type: {editor}').replace('{editor}', pseudo('Preferences')), exact: true }).click();
	await page.getByRole('menuitem', { name: pseudo('Node Editor'), exact: true }).click();

	// The workflow's own selector: its noun, given by the node editor, comes in the language shown (F6f).
	await expect(page.getByRole('button', { name: pseudo('Close {noun}').replace('{noun}', pseudo('workflow')), exact: true })).toBeVisible();
	await addNode(page, 'Create Task');
	const node = page.locator('.svelte-flow__node').filter({ hasText: pseudo('Create Task') });
	await node.getByRole('button', { name: pseudo('Choose {input}').replace('{input}', pseudo('Due')), exact: true }).click();
	const picker = page.getByRole('dialog', { name: pseudo('Date picker'), exact: true });
	await expect(picker.getByRole('button', { name: pseudo('Previous month'), exact: true })).toBeVisible();
});

test("the window's own text is wrapped, and setup's and sign-in's take the language kept in the browser (F6e)", async ({ page }) => {
	await openLayout(page);
	await choosePseudo(page);

	// The top bar's menus, built as they open.
	const bar = page.getByRole('toolbar', { name: pseudo('Top bar'), exact: true });
	await bar.getByRole('button', { name: pseudo('File'), exact: true }).click();
	await page.getByRole('menuitem', { name: pseudo('Add'), exact: true }).hover();
	await expect(page.getByRole('menuitem', { name: pseudo('Workflow'), exact: true })).toBeVisible();
	await page.keyboard.press('Escape');
	// An area's header, the editor's name filled in as it's shown.
	const editor = pseudo('{editor} header').replace('{editor}', pseudo('Preferences'));
	await expect(page.getByRole('toolbar', { name: editor, exact: true })).toBeVisible();

	// Sign-in is drawn before the layout loads, in the language kept in the browser.
	await signedOutHere(page);
	await page.goto('/');
	const card = page.getByRole('group', { name: pseudo('Sign in'), exact: true });
	await expect(card.getByRole('textbox', { name: pseudo('Username'), exact: true })).toBeVisible();
});

test("the node editor's text is wrapped, and the engine's is drawn translated, found by its English too (F6f)", async ({ page }) => {
	await openLayout(page);
	await choosePseudo(page);
	await page.getByRole('button', { name: pseudo('Editor type: {editor}').replace('{editor}', pseudo('Preferences')), exact: true }).click();
	await page.getByRole('menuitem', { name: pseudo('Node Editor'), exact: true }).click();

	// The Add menu's submenus are the engine's, translated.
	await overCanvas(page);
	await page.keyboard.press('Shift+A');
	const add = page.getByRole('menu', { name: pseudo('Add'), exact: true });
	await expect(add.getByRole('tab', { name: pseudo('Utilities'), exact: true })).toBeVisible();
	await page.keyboard.press('Escape');

	// Searched for by its English name, a node is drawn with its own and its sockets' translated.
	await addNode(page, 'Create Task');
	const node = page.locator('.svelte-flow__node').filter({ hasText: pseudo('Create Task') });
	await expect(node.getByRole('textbox', { name: pseudo('Due'), exact: true })).toBeVisible();

	// Suggestions in the engine's words are translated too (F6p).
	await node.getByRole('button', { name: pseudo('Show all {label} options').replace('{label}', pseudo('Assignee')), exact: true }).click();
	const assignees = page.getByRole('listbox', { name: pseudo('Assignee'), exact: true });
	await expect(assignees.getByText(pseudo('This Agent'), { exact: true })).toBeVisible();
	await page.keyboard.press('Escape');

	// The header's own menus.
	const header = page.getByRole('toolbar', { name: pseudo('{editor} header').replace('{editor}', pseudo('Node Editor')), exact: true });
	await header.getByRole('button', { name: pseudo('Node'), exact: true }).click();
	// Its key's shown beside it, in the language shown too.
	await expect(page.getByRole('menuitem', { name: `${pseudo('Make Group')} ${pseudo('Ctrl+G')}`, exact: true })).toBeVisible();
});

test("Chat's, the Agents editor's and the Prompts editor's text is wrapped, a node's name as a tool translated (F6g)", async ({ page }) => {
	await openLayout(page);
	await choosePseudo(page);
	const show = async (from: string, to: string) => {
		await page.getByRole('button', { name: pseudo('Editor type: {editor}').replace('{editor}', pseudo(from)), exact: true }).click();
		await page.getByRole('menuitem', { name: pseudo(to), exact: true }).click();
	};
	const header = (editor: string) => page.getByRole('toolbar', { name: pseudo('{editor} header').replace('{editor}', pseudo(editor)), exact: true });

	// The Agents editor: its list, and the Assistant's tools, whose node categories are the engine's.
	await show('Preferences', 'Agents');
	const tree = page.getByRole('tree', { name: pseudo('Agents'), exact: true });
	await tree.getByRole('treeitem', { name: /^AI\b/ }).click();
	await tree.getByRole('treeitem', { name: /^Agents\b/ }).click();
	await tree.getByRole('treeitem', { name: /^Assistant/ }).click();
	await page.getByRole('button', { name: pseudo('Add Node'), exact: true }).click();
	await expect(page.getByRole('menuitem', { name: pseudo('Text'), exact: true })).toBeVisible();
	await page.keyboard.press('Escape');

	// The Prompts editor's menus.
	await show('Agents', 'Prompts');
	await header('Prompts').getByRole('button', { name: pseudo('Prompt'), exact: true }).click();
	await expect(page.getByRole('menuitem', { name: pseudo('New Prompt'), exact: true })).toBeVisible();
	await page.keyboard.press('Escape');

	// A Chat editor's, and its composer.
	await show('Prompts', 'Chat');
	await header('Chat').getByRole('button', { name: pseudo('Chat'), exact: true }).click();
	await expect(page.getByRole('menuitem', { name: pseudo('New Temporary Chat'), exact: true })).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(page.getByRole('group', { name: pseudo('Message composer'), exact: true })).toBeVisible();
});

test("Preferences', the Resource Manager's, the File Browser's, the Text Editor's and Info's text is wrapped, a panel kept closed by its id (F6h)", async ({ page, request }) => {
	await openLayout(page);
	await choosePseudo(page);
	const show = async (from: string, to: string) => {
		await page.getByRole('button', { name: pseudo('Editor type: {editor}').replace('{editor}', pseudo(from)), exact: true }).click();
		await page.getByRole('menuitem', { name: pseudo(to), exact: true }).click();
	};
	const header = (editor: string) => page.getByRole('toolbar', { name: pseudo('{editor} header').replace('{editor}', pseudo(editor)), exact: true });

	// Preferences: a page's panels, and one closed kept by its id, not its translated title.
	await page.getByRole('tab', { name: pseudo('Themes'), exact: true }).click();
	await page.getByText(pseudo('Maximized Area'), { exact: true }).click();
	await expect
		.poll(async () => JSON.stringify(await (await request.get('/api/layout')).json()))
		.toContain('"themes/maximized-area"');

	// The Resource Manager's New menu.
	await show('Preferences', 'Resource Manager');
	await header('Resource Manager').getByRole('button', { name: pseudo('New'), exact: true }).click();
	await expect(page.getByRole('menuitem', { name: pseudo('New Workflow'), exact: true })).toBeVisible();
	await page.keyboard.press('Escape');

	// The File Browser's places, and the Text Editor with nothing open.
	await show('Resource Manager', 'File Browser');
	await expect(page.getByRole('button', { name: pseudo('Parent folder'), exact: true })).toBeVisible();
	await show('File Browser', 'Text Editor');
	await expect(page.getByText(pseudo('No text open.'), { exact: true }).first()).toBeVisible();

	// Info, below: its filters.
	await expect(page.getByRole('button', { name: pseudo('Clear the log'), exact: true })).toBeVisible();
});

test("Tasks', Automations', the Dashboard's and the Layout Editor's text is wrapped, the components' descriptors drawn translated (F6i)", async ({ page }) => {
	await openLayout(page);
	await choosePseudo(page);
	const show = async (from: string, to: string) => {
		await page.getByRole('button', { name: pseudo('Editor type: {editor}').replace('{editor}', pseudo(from)), exact: true }).click();
		await page.getByRole('menuitem', { name: pseudo(to), exact: true }).click();
	};
	const header = (editor: string) => page.getByRole('toolbar', { name: pseudo('{editor} header').replace('{editor}', pseudo(editor)), exact: true });

	// Tasks' View menu, and Automations' table.
	await show('Preferences', 'Tasks');
	await header('Tasks').getByRole('button', { name: pseudo('View'), exact: true }).click();
	await expect(page.getByRole('menuitem', { name: pseudo('As a Board'), exact: true })).toBeVisible();
	await page.keyboard.press('Escape');
	await show('Tasks', 'Automations');
	await expect(page.getByRole('columnheader', { name: pseudo('Next run'), exact: true })).toBeVisible();
	await show('Automations', 'Dashboard');
	await expect(page.getByText(pseudo('Choose a dashboard to show.'), { exact: true })).toBeVisible();

	// A new widget: the Add menu's groups and components, and a Column's properties, from the
	// descriptors' getters.
	await show('Dashboard', 'Layout Editor');
	await page.getByRole('button', { name: pseudo('New Widget'), exact: true }).click();
	await header('Layout Editor').getByRole('button', { name: pseudo('Add'), exact: true }).click();
	await page.getByRole('menuitem', { name: pseudo('Layout'), exact: true }).hover();
	await page.getByRole('menuitem', { name: pseudo('Arrange'), exact: true }).hover();
	await page.getByRole('menuitem', { name: pseudo('Column'), exact: true }).click();
	await expect(page.getByText(pseudo('Gap'), { exact: true }).first()).toBeVisible();
	await expect(page.getByText(pseudo('Padding'), { exact: true }).first()).toBeVisible();
});

test("an operation's refusal is translated from its message id, its values filled in (F6k)", async ({ page }) => {
	await openLayout(page);
	await choosePseudo(page);
	// A refusal as any request gets one: the engine's English and, beside it, its id and values.
	await page.evaluate(async () => {
		const { engineCall } = await import('/src/lib/app/engine.svelte.ts');
		await engineCall('GET', '/api/tasks/nope');
	});
	await expect(page.locator('.toast-message').getByText(pseudo('no task {task_id}').replace('{task_id}', "'nope'"), { exact: true })).toBeVisible();
});

test("a language written right to left mirrors what's in an area, not the areas or the canvas (f9c9)", async ({ page }) => {
	await openLayout(page);
	await choosePseudo(page, 'Pseudo-language (right to left)');
	const html = page.locator('html');
	await expect(html).toHaveAttribute('dir', 'rtl');
	await expect(html).toHaveAttribute('lang', 'qps-plocm');

	const editorType = (editor: string) => page.getByRole('button', { name: named('Editor type: {editor}', { editor: pseudo(editor) }), exact: true });
	await editorType('Preferences').click();
	await page.getByRole('menuitem', { name: pseudo('Node Editor'), exact: true }).click();
	const header = page.getByRole('toolbar', { name: named('{editor} header', { editor: pseudo('Node Editor') }), exact: true });
	const box = async (l: Locator) => (await l.boundingBox())!;

	// The header's row starts at the right: the editor type first, and its menu lined up with it there.
	const head = await box(header);
	const button = await box(editorType('Node Editor'));
	expect(button.x).toBeGreaterThan(head.x + head.width / 2);
	await editorType('Node Editor').click();
	const menu = await box(page.getByRole('menu').last());
	expect(Math.abs(menu.x + menu.width - (button.x + button.width))).toBeLessThan(2);
	await page.keyboard.press('Escape');

	// The toolbar is at the area's start, its right; the canvas keeps its graph left to right.
	const toolbar = await box(page.getByRole('complementary', { name: pseudo('Toolbar'), exact: true }));
	expect(toolbar.x).toBeGreaterThan(head.x + head.width / 2);
	await expect(page.locator('.svelte-flow').first()).toHaveCSS('direction', 'ltr');
	// The areas keep their places: the node editor still above Info.
	const info = await box(page.getByRole('toolbar', { name: named('{editor} header', { editor: pseudo('Info') }), exact: true }));
	expect(info.y).toBeGreaterThan(head.y);
});

test("a run's failure is translated from its node's message, its passes after it (F6l)", async ({ page }) => {
	await openLayout(page);
	await choosePseudo(page);
	// A failed node's error as the run's events send it: its English, and its message beside it.
	const shown = await page.evaluate(async () => {
		const { engineText } = await import('/src/lib/app/errors.ts');
		return engineText('No file at gone.txt, in pass 2', { id: 'No file at {path}', values: { path: 'gone.txt' }, passes: [2] });
	});
	const inner = pseudo('No file at {path}').replace('{path}', 'gone.txt');
	expect(shown).toBe(pseudo('{error}, in pass {pass}').replace('{error}', inner).replace('{pass}', '2'));
	// One that isn't a message is shown as it came.
	expect(await page.evaluate(async () => (await import('/src/lib/app/errors.ts')).engineText('RuntimeError: two'))).toBe('RuntimeError: two');
});
