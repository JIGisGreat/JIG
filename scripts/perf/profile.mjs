/* `npm run perf -- --profile <action>`: a CPU profile of one action, with the functions that took
   the most time of their own and the app's functions that took the most in all. */

import { bigCanvas } from './canvas.mjs';
import { bigWidgetLabel } from './layout.mjs';
import { DENSE_ACTIONS } from './dense.mjs';
import { posted, thousand } from './imports.mjs';
import { siteView, sitesShown } from './sites.mjs';
import { changed, made } from './tasks.mjs';
import { bigGraphShown, browse, centre, openBigGraph, switchArea, visibleNode } from './app.mjs';

/** Each action: what it needs seeded, getting ready, and the action itself. */
export const ACTIONS = {
	...DENSE_ACTIONS,
	/** Removing an import of 1,000 workflows, its 1,000 deletions announced (H133). */
	remove: {
		seeds: [],
		ready: async (page) => {
			const base = await page.evaluate(async () => (await fetch('/api/workflows/default-text-basics')).json());
			const body = { data: thousand(base, '1.0.0'), name: 'thousand.json', conflict: 'keep_both', allow_untrusted: true };
			page.__import = (await posted(page, '/api/import', body)).got.import;
			await page.waitForTimeout(3000);
		},
		act: async (page) => {
			await posted(page, `/api/imports/${page.__import}`, undefined, 'DELETE');
			await page.waitForTimeout(6000);
		}
	},
	open: { seeds: ['graph'], ready: async () => {}, act: (page) => openBigGraph(page) },
	selectall: {
		seeds: ['graph'],
		ready: (page) => bigGraph(page),
		act: (page) => page.keyboard.press('a')
	},
	drag: {
		seeds: ['graph'],
		ready: async (page) => {
			await bigGraph(page);
			const box = await visibleNode(page);
			await page.mouse.click(box.x + box.width / 2, box.y + 8);
			await page.waitForTimeout(500);
		},
		act: async (page) => {
			const node = page.locator('.svelte-flow__node.selected').first();
			const box = await node.boundingBox();
			const before = await node.getAttribute('style');
			await page.mouse.move(box.x + box.width / 2, box.y + 8);
			await page.mouse.down();
			for (let i = 0; i < 30; i++) {
				await page.mouse.move(box.x + box.width / 2 + i * 3, box.y + 8 + i);
				await page.waitForTimeout(16);
			}
			await page.mouse.up();
			if ((await node.getAttribute('style')) === before) console.log('  (nothing moved)');
		}
	},
	/** Dragging a node with Live on, which mustn't make the document as it moves (H106). */
	livedrag: {
		seeds: ['graph'],
		ready: async (page) => {
			await page.getByRole('toolbar', { name: 'Node Editor header' }).first().getByRole('button', { name: 'View', exact: true }).click();
			await page.getByRole('menuitem', { name: 'Live', exact: true }).click();
			await ACTIONS.drag.ready(page);
		},
		act: (page) => ACTIONS.drag.act(page)
	},
	/** Dragging a node in a zone, in Zoned Graph's 80 zones. */
	zonedrag: {
		seeds: ['graph'],
		ready: async (page) => {
			await browse(page, 'Browse workflows', /Zoned Graph/);
			await page.waitForFunction(() => document.querySelectorAll('.zr').length > 0);
			await zoomIn(page);
			const box = await visibleNode(page);
			await page.mouse.click(box.x + box.width / 2, box.y + 8);
			await page.waitForTimeout(500);
		},
		act: (page) => ACTIONS.drag.act(page)
	},
	/** Letting go of a node dragged over the canvas. */
	release: {
		seeds: ['graph'],
		ready: async (page) => {
			await bigGraph(page);
			const box = await visibleNode(page);
			await page.mouse.click(box.x + box.width / 2, box.y + 8);
			await page.mouse.down();
			for (let i = 0; i < 20; i++) {
				await page.mouse.move(box.x + box.width / 2 + i * 3, box.y + 8 + i);
				await page.waitForTimeout(16);
			}
			await page.waitForTimeout(500);
		},
		act: (page) => page.mouse.up()
	},
	/** Letting go of every node dragged. */
	releaseall: {
		seeds: ['graph'],
		ready: async (page) => {
			await bigGraph(page);
			await page.keyboard.press('a');
			const box = await visibleNode(page);
			await page.mouse.down();
			await page.mouse.move(box.x + box.width / 2, box.y + 8);
			await page.mouse.up();
			await page.mouse.move(box.x + box.width / 2, box.y + 8);
			await page.mouse.down();
			for (let i = 0; i < 20; i++) {
				await page.mouse.move(box.x + box.width / 2 + i * 3, box.y + 8 + i);
				await page.waitForTimeout(16);
			}
			await page.waitForTimeout(500);
		},
		act: (page) => page.mouse.up()
	},
	/** Hiding the unused sockets of every node (Ctrl+H), as the graph measurement has it: Big
	    Graph panned and zoomed, every node selected, those in view on the page. */
	hide: {
		seeds: ['graph'],
		ready: async (page) => {
			await openBigGraph(page);
			await page.waitForTimeout(1500);
			const { x, y } = await centre(page);
			await page.mouse.move(x, y);
			await page.mouse.down({ button: 'middle' });
			for (let i = 0; i < 60; i++) await page.mouse.move(x + i * 4, y + i * 2);
			await page.mouse.up({ button: 'middle' });
			for (let i = 0; i < 20; i++) await page.mouse.wheel(0, i < 10 ? 100 : -100);
			await page.waitForTimeout(500);
			await page.mouse.move(x, y);
			await page.keyboard.press('a');
			console.log(`  ${await page.locator('.svelte-flow__node').count()} nodes on the page`);
			await page.waitForTimeout(500);
		},
		act: (page) => page.keyboard.press('Control+h')
	},
	/** Showing them again (Ctrl+H). */
	show: {
		seeds: ['graph'],
		ready: async (page) => {
			await ACTIONS.hide.ready(page);
			await ACTIONS.hide.act(page);
			await page.waitForTimeout(1000);
		},
		act: (page) => page.keyboard.press('Control+h')
	},
	/** The Resource Manager's tiles from 256 px to 64, with what the whole run has in it: 500
	    images, 300 prompts, skills and workflows, and 200 agents (F2bq). */
	tiles: {
		seeds: ['images', 'library', 'workflows', 'agents'],
		ready: async (page) => {
			await switchArea(page, 'Node Editor', 'Resource Manager');
			await page.locator('label[data-tooltip="Thumbnails"]').first().click();
			await page.getByRole('listbox', { name: 'Resources' }).waitFor();
			await tileSize(page).fill('4');
			await page.waitForTimeout(1500);
		},
		act: (page) => tileSize(page).fill('2')
	},
	leave: {
		seeds: ['graph'],
		ready: (page) => bigGraph(page),
		act: (page) => browse(page, 'Browse workflows', /Text Basics/)
	},
	chat: {
		seeds: ['chat'],
		ready: (page) => switchArea(page, 'Node Editor', 'Chat'),
		act: async (page) => {
			await browse(page, 'Browse chats', /Long chat/);
			await page.getByText('Answer 249.').waitFor();
		}
	},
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
	/** The Sites editor's Pages to Posts, with 300 Pages and 500 posts (E136). */
	sites: { seeds: ['sites'], ready: (page) => sitesShown(page), act: (page) => siteView(page, 'Posts') },
	/** Back to a workspace showing Big Graph. */
	return: {
		seeds: ['graph'],
		ready: async (page) => {
			await bigGraph(page);
			await page.getByRole('tab', { name: 'Home' }).click();
			await page.waitForTimeout(1000);
		},
		act: async (page) => {
			await page.getByRole('tab', { name: 'Layout' }).click();
			await bigGraphShown(page);
		}
	},
	/** Opening the node toolbar (T), its Add list of every node type. */
	toolbar: {
		seeds: [],
		// It's open in the Layout workspace: closed first.
		ready: async (page) => {
			await page.getByRole('button', { name: /^Toolbar/ }).first().click();
			await page.getByRole('searchbox', { name: 'Search nodes' }).waitFor({ state: 'detached' });
			await page.waitForTimeout(500);
		},
		act: async (page) => {
			await page.getByRole('button', { name: /^Toolbar/ }).first().click();
			await page.getByRole('searchbox', { name: 'Search nodes' }).waitFor();
		}
	},
	/** Opening the command palette (F3) over the node editor. */
	palette: {
		seeds: ['library', 'workflows'],
		ready: (page) => paletteReady(page),
		act: async (page) => {
			await page.keyboard.press('F3');
			await paletteField(page).waitFor();
		}
	},
	/** Typing a word in the command palette. */
	type: {
		seeds: ['library', 'workflows'],
		ready: async (page) => {
			await paletteReady(page);
			await page.keyboard.press('F3');
			await paletteField(page).waitFor();
			await page.waitForTimeout(1000);
		},
		act: (page) => paletteField(page).pressSequentially('text')
	},
	/** Opening Big Canvas, 50 windows at 100%. */
	canvas: {
		seeds: [],
		ready: async (page) => {
			await bigCanvas(page);
			await page.waitForTimeout(1000);
		},
		act: (page) => page.getByRole('tab', { name: 'Big Canvas' }).click()
	},
	/** Searching Preferences for a word all 300 known hosts say, from Connections › SSH Keys (E115). */
	prefsearch: {
		seeds: ['prefs'],
		ready: async (page) => {
			await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
			await page.getByRole('menuitem', { name: 'Preferences…' }).click();
			const prefs = page.getByRole('dialog', { name: 'Preferences' });
			await prefs.getByRole('tab', { name: 'Connections', exact: true }).click();
			await prefs.getByRole('tab', { name: 'SSH Keys', exact: true }).click();
			await prefs.getByRole('cell', { name: 'host-000.example.org', exact: true }).waitFor();
			await page.waitForTimeout(1000);
		},
		act: async (page) => {
			const prefs = page.getByRole('dialog', { name: 'Preferences' });
			await prefs.getByRole('searchbox', { name: 'Search Preferences' }).fill('example');
			await prefs.getByRole('cell', { name: 'host-000.example.org', exact: true }).waitFor();
		}
	},
	workspace: {
		seeds: [],
		ready: async (page) => {
			await page.getByRole('tab', { name: 'Home' }).click();
			await page.waitForTimeout(1000);
		},
		act: (page) => page.getByRole('tab', { name: 'Layout' }).click()
	},
	/** Letting go of a stroke drawn with D on Big Canvas, its 500 strokes kept. */
	stroke: {
		seeds: [],
		ready: async (page) => {
			await bigCanvas(page);
			await page.getByRole('tab', { name: 'Big Canvas' }).click();
			await page.waitForTimeout(1500);
			const plane = await page.getByRole('application', { name: 'Canvas' }).boundingBox();
			const at = { x: plane.x + 60, y: plane.y + plane.height - 60 };
			await page.mouse.move(at.x, at.y);
			await page.keyboard.down('d');
			await page.mouse.down();
			for (let i = 0; i < 40; i++) {
				await page.mouse.move(at.x + i * 6, at.y - 40 + Math.sin(i / 5) * 30);
				await page.waitForTimeout(16);
			}
		},
		act: async (page) => {
			await page.mouse.up();
			await page.keyboard.up('d');
			await page.waitForTimeout(1000);
		}
	},
	/** Typing in a button's Label on Big Widget's 301 components, until it's drawn. */
	relabel: {
		seeds: [],
		ready: (page) => bigWidgetLabel(page),
		act: async (page) => {
			await page.keyboard.type(' go faster');
			await page.locator('[data-wc="bt7"]').getByText('Run 7 go faster').waitFor();
		}
	}
};

const tileSize = (page) => page.getByRole('toolbar', { name: 'Resource Manager header' }).first().getByRole('slider', { name: 'Thumbnail size' });

const paletteField = (page) => page.getByRole('dialog', { name: 'Command Palette' }).getByRole('combobox', { name: 'Search', exact: true });

/** The pointer over the node editor, where F3 opens the palette. */
async function paletteReady(page) {
	const pane = await page.locator('.svelte-flow__pane').first().boundingBox();
	await page.mouse.move(pane.x + pane.width / 2, pane.y + pane.height / 2);
	await page.waitForTimeout(500);
}

/** Big Graph, zoomed in on its middle as far as a few dozen nodes. */
async function bigGraph(page) {
	await openBigGraph(page);
	await zoomIn(page);
}

/** The view zoomed in on the canvas's middle as far as a few dozen nodes. */
async function zoomIn(page) {
	await page.waitForTimeout(1500);
	const pane = await page.locator('.svelte-flow__pane').first().boundingBox();
	await page.mouse.move(pane.x + pane.width / 2, pane.y + pane.height / 2);
	for (let i = 0; i < 4; i++) await page.mouse.wheel(0, -300);
	await page.waitForTimeout(500);
}

/** Profile `action` and print the top functions. */
export async function profile(page, cdp, action) {
	await action.ready(page);
	await cdp.send('Profiler.enable');
	await cdp.send('Profiler.setSamplingInterval', { interval: 100 });
	await cdp.send('Profiler.start');
	await action.act(page);
	await page.waitForLoadState('networkidle');
	await page.waitForTimeout(1000);
	const { profile } = await cdp.send('Profiler.stop');

	const byId = new Map(profile.nodes.map((n) => [n.id, n]));
	const parent = new Map();
	for (const n of profile.nodes) for (const c of n.children ?? []) parent.set(c, n.id);
	const spent = new Map();
	for (let i = 0; i < profile.samples.length; i++) spent.set(profile.samples[i], (spent.get(profile.samples[i]) ?? 0) + profile.timeDeltas[i] / 1000);
	const where = (n) =>
		`${n.callFrame.functionName || '(anon)'} ${n.callFrame.url.replace(/^.*\/(src|node_modules|deps)\//, '').split('?')[0]}:${n.callFrame.lineNumber + 1}`;
	const self = new Map();
	const total = new Map();
	for (const [id, t] of spent) {
		const k = where(byId.get(id));
		self.set(k, (self.get(k) ?? 0) + t);
		const seen = new Set();
		for (let cur = id; cur != null; cur = parent.get(cur)) {
			const k2 = where(byId.get(cur));
			if (seen.has(k2)) continue;
			seen.add(k2);
			total.set(k2, (total.get(k2) ?? 0) + t);
		}
	}
	const skip = (k) => /^\((idle|program|root)\)/.test(k);
	const top = (m, n, keep = () => true) =>
		[...m]
			.filter(([k]) => !skip(k) && keep(k))
			.sort((a, b) => b[1] - a[1])
			.slice(0, n);
	console.log('  Self time');
	for (const [k, t] of top(self, 20)) console.log(`  ${t.toFixed(0).padStart(6)} ms  ${k}`);
	console.log("  Total time, the app's code");
	for (const [k, t] of top(total, 40, (k) => k.includes('lib/') || k.includes('routes/'))) console.log(`  ${t.toFixed(0).padStart(6)} ms  ${k}`);
	console.log('  Total time, Svelte Flow');
	for (const [k, t] of top(total, 15, (k) => k.includes('xyflow') || k.includes('esm-'))) console.log(`  ${t.toFixed(0).padStart(6)} ms  ${k}`);
}

/** `--trace <action>`: a Chrome trace of `action`, summed by what the main thread did, with the
    biggest style recalculations and how many elements each touched. */
export async function trace(browser, page, action) {
	await action.ready(page);
	await browser.startTracing(page, { categories: ['devtools.timeline', 'disabled-by-default-devtools.timeline'] });
	await action.act(page);
	await page.waitForLoadState('networkidle');
	await page.waitForTimeout(1000);
	const events = JSON.parse((await browser.stopTracing()).toString()).traceEvents;
	const main = events.find((e) => e.name === 'thread_name' && e.args?.name === 'CrRendererMain');
	const ours = events.filter((e) => e.ph === 'X' && main && e.pid === main.pid && e.tid === main.tid);
	const by = new Map();
	for (const e of ours) by.set(e.name, (by.get(e.name) ?? 0) + e.dur / 1000);
	console.log('  Main thread');
	for (const [k, t] of [...by].sort((a, b) => b[1] - a[1]).slice(0, 12)) console.log(`  ${t.toFixed(0).padStart(6)} ms  ${k}`);
	console.log('  Style recalculations');
	const styles = ours.filter((e) => e.name === 'UpdateLayoutTree').sort((a, b) => b.dur - a.dur).slice(0, 8);
	for (const e of styles) console.log(`  ${(e.dur / 1000).toFixed(1).padStart(6)} ms  ${e.args?.elementCount ?? '?'} elements`);
}
