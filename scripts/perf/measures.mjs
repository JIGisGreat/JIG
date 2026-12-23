/* What `npm run perf` measures, in a real browser (and the engine's requests for `library`).
   Each measurement names the seeds it needs and starts from the Layout workspace's top area
   showing a Node Editor. */

import { act, clicked, fps, frames, median } from './timing.mjs';
import { bigGraphShown, browse, centre, openBigGraph, switchArea, visibleNode } from './app.mjs';
import { activity } from './activity.mjs';
import { find } from './finding.mjs';
import { images } from './images.mjs';
import { viewer } from './viewer.mjs';
import { video } from './video.mjs';
import { canvas } from './canvas.mjs';
import { effects } from './effects.mjs';
import { layout } from './layout.mjs';
import { dense } from './dense.mjs';
import { agents } from './agents.mjs';
import { chat, chats } from './chat.mjs';
import { wires } from './wires.mjs';
import { charts } from './charts.mjs';
import { state } from './state.mjs';
import { preferences } from './preferences.mjs';
import { sites } from './sites.mjs';
import { building } from './building.mjs';
import { imports } from './imports.mjs';
import { columns, library, resources, thumbnails } from './resources.mjs';

async function graph({ page }) {
	await act(page, 'open Big Graph (481 nodes)', () => openBigGraph(page));
	const { x, y } = await centre(page);
	await fps(page, 'pan (middle-drag) 60 steps', async () => {
		await page.mouse.move(x, y);
		await page.mouse.down({ button: 'middle' });
		for (let i = 0; i < 60; i++) {
			await page.mouse.move(x + i * 4, y + i * 2);
			await frames(page);
		}
		await page.mouse.up({ button: 'middle' });
	});
	await fps(page, 'zoom (wheel) 20 steps', async () => {
		await page.mouse.move(x, y);
		for (let i = 0; i < 20; i++) {
			await page.mouse.wheel(0, i < 10 ? 100 : -100);
			await frames(page);
		}
	});
	await act(page, 'select all (A)', async () => {
		await page.mouse.move(x, y);
		await page.keyboard.press('a');
	});
	await act(page, 'hide unused sockets on all (Ctrl+H)', () => page.keyboard.press('Control+h'));
	await act(page, 'show them again (Ctrl+H)', () => page.keyboard.press('Control+h'));
	await fps(page, 'move all (G) 30 steps', async () => {
		await page.mouse.move(x, y);
		await page.keyboard.press('g');
		for (let i = 0; i < 30; i++) {
			await page.mouse.move(x + i * 3, y + i);
			await frames(page);
		}
	});
	await act(page, 'confirm the move (click)', () => page.mouse.click(x + 90, y + 30));
	const nb = await visibleNode(page);
	const drag = async (what, b = nb) => {
		await fps(page, `drag ${what} 30 steps`, async () => {
			await page.mouse.move(b.x + b.width / 2, b.y + 8);
			await page.mouse.down();
			for (let i = 0; i < 30; i++) {
				await page.mouse.move(b.x + b.width / 2 + i * 3, b.y + 8 + i);
				await frames(page);
			}
		});
		await act(page, `let go of ${what}`, () => page.mouse.up());
	};
	// Every node is still selected.
	await drag('481 nodes');
	await act(page, 'click empty canvas (deselect)', () => page.mouse.click(nb.x - 40, nb.y - 40));
	await act(page, 'click one node', () => page.mouse.click(nb.x + nb.width / 2, nb.y + 8));
	await drag('one node');
	// Live on: while a button is held, a move must not make the document (docs/graph/execution/caching-and-live-runs.md#live-while-dragging).
	const view = page.getByRole('toolbar', { name: 'Node Editor header' }).first().getByRole('button', { name: 'View', exact: true });
	const live = async () => {
		await view.click();
		await page.getByRole('menuitem', { name: 'Live', exact: true }).click();
	};
	await act(page, 'Live on', live);
	const nl = await visibleNode(page);
	await page.mouse.click(nl.x + nl.width / 2, nl.y + 8);
	await drag('one node with Live on', nl);
	await page.mouse.move(x, y);
	await page.keyboard.press('a');
	await drag('481 nodes with Live on', await visibleNode(page));
	await page.mouse.click(nb.x - 40, nb.y - 40);
	await act(page, 'Live off', live);
	const nr = await visibleNode(page);
	await fps(page, 'widen one node (right edge) 30 steps', async () => {
		await page.mouse.move(nr.x + nr.width, nr.y + 8);
		await page.mouse.down();
		for (let i = 0; i < 30; i++) {
			await page.mouse.move(nr.x + nr.width + i * 3, nr.y + 8);
			await frames(page);
		}
		await page.mouse.up();
	});
	const minimap = async () => {
		await view.click();
		await page.getByRole('menuitem', { name: 'Minimap', exact: true }).click();
	};
	await act(page, 'minimap on', minimap);
	await fps(page, 'pan with the minimap 60 steps', async () => {
		await page.mouse.move(x, y);
		await page.mouse.down({ button: 'middle' });
		for (let i = 0; i < 60; i++) {
			await page.mouse.move(x - i * 4, y - i * 2);
			await frames(page);
		}
		await page.mouse.up({ button: 'middle' });
	});
	const nm = await visibleNode(page);
	await fps(page, 'drag one node with the minimap 30 steps', async () => {
		await page.mouse.move(nm.x + nm.width / 2, nm.y + 8);
		await page.mouse.down();
		for (let i = 0; i < 30; i++) {
			await page.mouse.move(nm.x + nm.width / 2 + i * 3, nm.y + 8 + i);
			await frames(page);
		}
		await page.mouse.up();
	});
	await act(page, 'minimap off', minimap);
	// The sidebar's Node tab follows the selected node, its Properties drawn through its widgets.
	await page.mouse.move(x, y);
	await act(page, 'sidebar on (N)', () => page.keyboard.press('n'));
	const ns = await visibleNode(page);
	await act(page, 'click one node with the sidebar', () => page.mouse.click(ns.x + ns.width / 2, ns.y + 8));
	await fps(page, 'drag one node with the sidebar 30 steps', async () => {
		await page.mouse.move(ns.x + ns.width / 2, ns.y + 8);
		await page.mouse.down();
		for (let i = 0; i < 30; i++) {
			await page.mouse.move(ns.x + ns.width / 2 + i * 3, ns.y + 8 + i);
			await frames(page);
		}
		await page.mouse.up();
	});
	await page.mouse.move(x, y);
	await act(page, 'sidebar off (N)', () => page.keyboard.press('n'));
	await page.getByRole('tab', { name: 'Home' }).click();
	await page.waitForTimeout(500);
	await act(page, 'workspace showing it: Home → Layout', async () => {
		await page.getByRole('tab', { name: 'Layout' }).click();
		await bigGraphShown(page);
	});
	await act(page, 'back to Text Basics', () => browse(page, 'Browse workflows', /Text Basics/));
	// Every node type's sockets against the one dragged from, once the view has settled on it
	// (it's still moving just after the workflow is shown).
	const handle = page.locator('.svelte-flow__handle.source').first();
	let out = await handle.boundingBox();
	for (let was = null; JSON.stringify(out) !== JSON.stringify(was); ) {
		was = out;
		await frames(page);
		out = await handle.boundingBox();
	}
	const pane = await page.locator('.svelte-flow__pane').first().boundingBox();
	await act(page, 'link let go in empty space: the search', async () => {
		await page.mouse.move(out.x + out.width / 2, out.y + out.height / 2);
		await page.mouse.down();
		await page.mouse.move(pane.x + pane.width / 2, pane.y + pane.height - 60, { steps: 5 });
		await page.mouse.up();
		await page.locator('.pm').waitFor();
	});
	await page.keyboard.press('Escape');
}

/** Finding things (E2): the Add menu with 300 prompts in two of its menus, Go to Frame and the
    sidebar's View tab with 80 frames, dragging a framed node, Shift+H on every node, and opening
    a graph of 80 zones and dragging a node in one. */
async function organize({ page }) {
	const { x, y } = await centre(page);
	await page.mouse.move(x, y);
	const domain = (name) => page.locator('.mega').getByRole('tab', { name, exact: true }).click();
	await act(page, 'Add menu (Shift+A), 300 prompts', async () => {
		await page.keyboard.press('Shift+A');
		await page.locator('.mega').waitFor();
	});
	await act(page, 'Add › 3D (138 nodes)', () => domain('3D'));
	await act(page, 'Add › Resources (66 nodes, the prompts twice)', () => domain('Resources'));
	await page.keyboard.press('Escape');
	await page.mouse.move(x, y);
	await act(page, 'Add menu again, on Resources', async () => {
		await page.keyboard.press('Shift+A');
		await page.locator('.mega').waitFor();
	});
	await act(page, 'search the Add menu ("prompt 1")', () => page.keyboard.type('prompt 1'));
	await page.keyboard.press('Escape');
	await page.locator('.mega').waitFor({ state: 'detached' });

	await act(page, 'open Framed Graph (481 nodes, 80 frames)', async () => {
		await browse(page, 'Browse workflows', /Framed Graph/);
		await page.waitForFunction(() => {
			const header = document.querySelector('[role="toolbar"][aria-label="Node Editor header"]');
			return [...(header?.querySelectorAll('input') ?? [])].some((i) => i.value === 'Framed Graph') && document.querySelectorAll('.svelte-flow__node').length > 0;
		});
	});
	const view = page.getByRole('toolbar', { name: 'Node Editor header' }).first().getByRole('button', { name: 'View', exact: true });
	await act(page, 'View › Go to Frame (80 frames)', async () => {
		await view.click();
		await page.getByRole('menuitem', { name: 'Go to Frame', exact: true }).click();
	});
	await act(page, 'go to a frame', () => page.getByRole('menuitem', { name: 'Copy 45', exact: true }).click());
	await page.mouse.move(x, y);
	await act(page, 'sidebar on (N)', () => page.keyboard.press('n'));
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	await act(page, 'sidebar View tab (80 frames)', () => sidebar.getByRole('tab', { name: 'View' }).click());
	await act(page, 'go to a frame from the sidebar', () => sidebar.getByRole('treeitem', { name: 'Copy 12' }).getByRole('button').click());
	const nf = await visibleNode(page);
	await fps(page, 'drag one framed node 30 steps', async () => {
		await page.mouse.move(nf.x + nf.width / 2, nf.y + 8);
		await page.mouse.down();
		for (let i = 0; i < 30; i++) {
			await page.mouse.move(nf.x + nf.width / 2 + i * 3, nf.y + 8 + i);
			await frames(page);
		}
		await page.mouse.up();
	});
	await page.mouse.move(x, y);
	await act(page, 'sidebar off (N)', () => page.keyboard.press('n'));
	await page.mouse.move(x, y);
	await page.keyboard.press('a');
	await act(page, 'fold every preview (Shift+H)', () => page.keyboard.press('Shift+H'));
	await act(page, 'open them again (Shift+H)', () => page.keyboard.press('Shift+H'));
	await act(page, 'open Zoned Graph (641 nodes, 80 zones)', async () => {
		await browse(page, 'Browse workflows', /Zoned Graph/);
		await page.waitForFunction(() => document.querySelectorAll('.zr').length > 0);
	});
	// Zoomed in on a few zones, as the framed node was dragged in its frame.
	await page.mouse.move(x, y);
	for (let i = 0; i < 4; i++) await page.mouse.wheel(0, -300);
	await page.waitForTimeout(500);
	const nz = await visibleNode(page);
	await fps(page, 'drag one node in a zone 30 steps', async () => {
		await page.mouse.move(nz.x + nz.width / 2, nz.y + 8);
		await page.mouse.down();
		for (let i = 0; i < 30; i++) {
			await page.mouse.move(nz.x + nz.width / 2 + i * 3, nz.y + 8 + i);
			await frames(page);
		}
		await page.mouse.up();
	});
	await act(page, 'back to Text Basics', () => browse(page, 'Browse workflows', /Text Basics/));
	const toggle = page.getByRole('button', { name: /^Toolbar/ }).first();
	await median('toolbar on (T), 300 prompts', 7, async () => {
		await clicked(page, toggle);
		return clicked(page, toggle);
	});
}

async function tasks({ page }) {
	await act(page, 'switch area to Tasks (500 tasks)', () => switchArea(page, 'Node Editor', 'Tasks'));
	// 2,500 more in one request (QA-155), and selecting one of the 3,000.
	await act(page, 'make 2,500 more in one request', () =>
		page.evaluate(async () => {
			const made = Array.from({ length: 2500 }, (_, i) => ({ title: `More task ${i}` }));
			const r = await fetch('/api/tasks', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(made) });
			if (!r.ok) throw new Error(`POST /api/tasks: ${r.status}`);
		}).then(() => page.waitForFunction(() => [...document.querySelectorAll('.tr-count')].some((c) => Number(c.textContent) >= 3000)))
	);
	await act(page, 'select a task (of 3,000)', () => page.locator('.tr-row').nth(5).click());
	await act(page, 'select another', () => page.locator('.tr-row').nth(8).click());
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Tasks', 'Node Editor'));
}

async function table({ page }) {
	await act(page, 'switch area to Database', () => switchArea(page, 'Node Editor', 'Database'));
	await act(page, 'open table big (5,000 rows)', () => page.getByText('big', { exact: true }).first().click());
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Database', 'Node Editor'));
}

async function toolbar({ page }) {
	const toggle = page.getByRole('button', { name: /^Toolbar/ }).first();
	await median('toolbar on (T)', 7, async () => {
		await clicked(page, toggle);
		return clicked(page, toggle);
	});
}

/** The command palette over the node editor, with 300 workflows in File › Open and 300 prompts
    in two of the Add menu's menus; typed in once it's settled, so its opening isn't timed again. */
async function palette({ page }) {
	const field = page.getByRole('dialog', { name: 'Command Palette' }).getByRole('combobox', { name: 'Search', exact: true });
	const { x, y } = await centre(page);
	await page.mouse.move(x, y);
	await median('command palette (F3) open and closed', 5, async () => {
		const wall = await act(page, 'open the command palette', async () => {
			await page.keyboard.press('F3');
			await field.waitFor();
		});
		await page.keyboard.press('Escape');
		await field.waitFor({ state: 'hidden' });
		return wall;
	});
	await page.keyboard.press('F3');
	await field.waitFor().then(() => page.waitForTimeout(500));
	await act(page, 'type in the command palette', () => field.pressSequentially('text'));
	await act(page, 'clear the command palette', () => field.fill(''));
	await page.keyboard.press('Escape');
}

async function workspace({ page }) {
	await median('workspace Home → Layout', 7, async () => {
		await clicked(page, page.getByRole('tab', { name: 'Home' }));
		await page.waitForTimeout(200);
		return clicked(page, page.getByRole('tab', { name: 'Layout' }));
	});
}

/** The File Browser's Tree display, with 30 folders of 30 files open in it. */
async function tree({ page }) {
	await act(page, 'switch area to File Browser', () => switchArea(page, 'Node Editor', 'File Browser'));
	const list = page.getByRole('listbox', { name: 'Files' });
	await act(page, 'go into big/', () => list.getByRole('option', { name: /^big / }).dblclick());
	await act(page, 'show as a tree', () => page.locator('label[data-tooltip="Tree"]').first().click());
	await act(page, 'open a folder (30 files)', () => list.locator('.fb-twist').first().click());
	await act(page, 'open the other 29 (900 files shown)', async () => {
		// Rows are drawn only in view: a folder drawn is brought to the middle before its click, so
		// the list redrawing as it scrolls doesn't take the arrow away, and with none drawn the list
		// scrolls on a page to the next.
		for (let opened = 0; opened < 29; ) {
			const path = await list.locator('[aria-expanded="false"]').first().getAttribute('data-path', { timeout: 200 }).catch(() => null);
			if (path) {
				const row = list.locator(`[data-path="${path}"]`);
				await row.evaluate((e) => e.scrollIntoView({ block: 'center' }));
				await row.locator('.fb-twist').click();
				opened++;
				// Its files come after the arrow turns: wait for them, or the rows below move as the next
				// folder is scrolled to.
				await list.locator(`[aria-setsize="${60 + 30 * opened}"]`).first().waitFor();
			} else {
				await list.evaluate((e) => {
					let p = e.parentElement;
					while (p && !/(auto|scroll)/.test(getComputedStyle(p).overflowY)) p = p.parentElement;
					if (p) p.scrollTop += p.clientHeight;
				});
				await page.waitForTimeout(50);
			}
		}
		// 30 folders open: each folder's row and its 30 files'.
		await list.locator('[aria-setsize="930"]').first().waitFor();
	});
	await act(page, 'select a file', () => list.getByRole('option', { name: /^file 7\.md / }).first().click());
	await act(page, 'search the tree (30 matches)', () => page.getByRole('searchbox', { name: 'Search this folder' }).fill('file 7.md'));
	await act(page, 'clear the search', () => page.getByRole('searchbox', { name: 'Search this folder' }).fill(''));
	await act(page, 'refresh (31 folders listed)', () => page.getByRole('toolbar', { name: 'File Browser header' }).getByRole('button', { name: 'Refresh' }).click());
	// Back up to the files folder, where the File Browser opens next (the viewer and video measurements).
	await page.getByRole('toolbar', { name: 'File Browser header' }).getByRole('button', { name: 'Parent folder' }).click();
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'File Browser', 'Node Editor'));
}

/** Opening Big Graph again and again, back to Text Basics between: one opening's time is too
    noisy to compare a change by (B52). */
async function open({ page }) {
	await median('open Big Graph (481 nodes)', 7, async () => {
		const wall = await act(page, 'open Big Graph', () => openBigGraph(page));
		await browse(page, 'Browse workflows', /Text Basics/);
		await page.waitForLoadState('networkidle');
		return wall;
	});
}

export const MEASURES = {
	graph: { seeds: ['graph'], run: graph },
	open: { seeds: ['graph'], run: open },
	dense: { seeds: ['dense'], run: dense },
	agents: { seeds: ['agents'], run: agents },
	chat: { seeds: ['chat'], run: chat },
	chats: { seeds: ['chats'], run: chats },
	tasks: { seeds: ['tasks'], run: tasks },
	table: { seeds: ['table'], run: table },
	organize: { seeds: ['graph', 'library'], run: organize },
	toolbar: { seeds: [], run: toolbar },
	workspace: { seeds: [], run: workspace },
	palette: { seeds: ['library', 'workflows'], run: palette },
	library: { seeds: ['library'], run: library, engineOnly: true },
	resources: { seeds: ['library', 'workflows'], run: resources, engineOnly: true },
	columns: { seeds: ['library', 'workflows'], run: columns },
	tree: { seeds: ['files'], run: tree },
	thumbnails: { seeds: ['library', 'workflows'], run: thumbnails },
	images: { seeds: ['images'], run: images },
	viewer: { seeds: ['viewer'], run: viewer },
	video: { seeds: ['video'], run: video },
	activity: { seeds: ['activity'], run: activity, engineOnly: true },
	find: { seeds: ['find'], run: find, engineOnly: true },
	canvas: { seeds: [], run: canvas },
	effects: { seeds: [], run: effects },
	layout: { seeds: [], run: layout },
	wires: { seeds: [], run: wires },
	charts: { seeds: [], run: charts },
	state: { seeds: ['state'], run: state },
	preferences: { seeds: ['prefs'], run: preferences },
	sites: { seeds: ['sites'], run: sites },
	building: { seeds: [], run: building },
	imports: { seeds: [], run: imports }
};
