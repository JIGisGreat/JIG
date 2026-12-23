/* Getting around the app in the browser, for the measurements and the profiles: switching an
   area's editor, browsing, opening Big Graph and finding a node on the canvas. */

/** The box of a node well inside the canvas. */
export async function visibleNode(page) {
	const pane = await page.locator('.svelte-flow__pane').first().boundingBox();
	const boxes = await page.locator('.svelte-flow__node').evaluateAll((els) =>
		els.map((e) => {
			const r = e.getBoundingClientRect();
			return { x: r.x, y: r.y, width: r.width, height: r.height };
		})
	);
	return boxes.find(
		(b) => b.x > pane.x + 100 && b.y > pane.y + 100 && b.x + b.width < pane.x + pane.width - 200 && b.y + b.height < pane.y + pane.height - 100
	);
}

export async function switchArea(page, from, to) {
	await page.getByRole('button', { name: `Editor type: ${from}` }).first().click();
	await page.getByRole('menuitem', { name: to, exact: true }).click();
	await page.getByRole('toolbar', { name: `${to} header` }).first().waitFor();
}

/** Opens the browser and picks `item`. A browser's list is read as its editor comes; opened
    before the read lands (an area just switched to Chat, with 500 chats), the menu lists it as it
    lands (H64, H81). A browser with tabs opens on Recent with its search focused (E84), so
    `item` is searched for when it isn't there. */
export async function browse(page, label, item) {
	await page.getByRole('button', { name: label }).first().click();
	const menu = page.getByRole('menu').first();
	await menu.waitFor();
	const search = menu.getByRole('textbox');
	if ((await menu.getByRole('menuitem', { name: item }).count()) === 0 && (await search.count()) > 0)
		await search.fill(item.source.replace(/^\^|\$$/g, ''));
	await menu.getByRole('menuitem', { name: item }).first().click();
}

export async function openBigGraph(page) {
	await browse(page, 'Browse workflows', /Big Graph/);
	await bigGraphShown(page);
}

/** Big Graph is on the canvas: its name in the header and its nodes drawn. Only the nodes in
    view stay on the page once measured, so their number doesn't say. */
export async function bigGraphShown(page) {
	await page.waitForFunction(() => {
		const header = document.querySelector('[role="toolbar"][aria-label="Node Editor header"]');
		const named = [...(header?.querySelectorAll('input') ?? [])].some((i) => i.value === 'Big Graph');
		return named && document.querySelectorAll('.svelte-flow__node').length > 0;
	});
}

/** The middle of the canvas. */
export async function centre(page) {
	const pane = await page.locator('.svelte-flow__pane').first().boundingBox();
	return { x: pane.x + pane.width / 2, y: pane.y + pane.height / 2 };
}
