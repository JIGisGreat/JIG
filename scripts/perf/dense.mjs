/* `npm run perf -- dense`: Dense Graph (QA-154), 1,000 nodes and 1,800 links, 600 of them into
   one Join Strings: opening it, panning, every node in view (Home) and panning, Select All,
   muting every node and back and undoing both, Ctrl+H and undoing it (H189), moving them all
   (G), undoing that, saving, and grouping them (Ctrl+G) and undoing it, with each step of G and
   of a drag with the mouse timed on its own before saving (H188). Its profile actions are here
   too (`--profile denseopen` and the rest). */

import { act, fps, frames } from './timing.mjs';
import { browse, centre, visibleNode } from './app.mjs';

/** Dense Graph is on the canvas: its name in the header and nodes drawn. */
export async function openDense(page) {
	await browse(page, 'Browse workflows', /Dense Graph/);
	await page.waitForFunction(() => {
		const header = document.querySelector('[role="toolbar"][aria-label="Node Editor header"]');
		const named = [...(header?.querySelectorAll('input') ?? [])].some((i) => i.value === 'Dense Graph');
		return named && document.querySelectorAll('.svelte-flow__node').length > 0;
	});
	await quiet(page);
}

/** Until ten frames in a row come quickly: Svelte Flow draws every node once to measure it,
    after the first are on the canvas. */
const quiet = (page) =>
	page.evaluate(
		() =>
			new Promise((done) => {
				let last = performance.now();
				let calm = 0;
				const tick = (now) => {
					calm = now - last < 50 ? calm + 1 : 0;
					last = now;
					if (calm >= 10) done();
					else requestAnimationFrame(tick);
				};
				requestAnimationFrame(tick);
			})
	);

const pan = async (page, steps) => {
	const { x, y } = await centre(page);
	await page.mouse.move(x, y);
	await page.mouse.down({ button: 'middle' });
	for (let i = 0; i < steps; i++) {
		await page.mouse.move(x + i * 8, y + i * 4);
		await frames(page);
	}
	await page.mouse.up({ button: 'middle' });
};

const selectAll = async (page) => {
	const { x, y } = await centre(page);
	await page.mouse.move(x, y);
	await page.keyboard.press('a');
};

/** Until `fn` (run in the page) is true, so an action that didn't happen fails rather than
    reporting a time. */
const until = (page, what, fn, arg) =>
	page.waitForFunction(fn, arg, { timeout: 30_000 }).catch((e) => {
		throw new Error(`Dense Graph: ${what} didn't happen (${e.message.split('\n')[0]})`);
	});

/** The first drawn node's place, as it moves with G. */
const firstAt = (page) =>
	page.evaluate(() => document.querySelector('.svelte-flow__node')?.getBoundingClientRect().x ?? 0);

/** How many sockets are drawn. */
const handles = (page) => page.evaluate(() => document.querySelectorAll('.svelte-flow__handle').length);

const moveAll = async (page) => {
	const { x, y } = await centre(page);
	await page.mouse.move(x, y);
	const was = await firstAt(page);
	await page.keyboard.press('g');
	for (let i = 0; i < 10; i++) {
		await page.mouse.move(x + i * 6, y + i * 2);
		await frames(page);
	}
	await page.mouse.click(x + 60, y + 20);
	await until(page, 'the move (G)', (at) => (document.querySelector('.svelte-flow__node')?.getBoundingClientRect().x ?? 0) !== at, was);
};

/** Each step's own time, from the pointer moving until it's drawn (two frames): a step is one
    long frame, so frame times' percentiles would hide it among the quick ones. */
const stepped = async (name, steps, step) => {
	const times = [];
	for (let i = 1; i <= steps; i++) {
		const t = performance.now();
		await step(i);
		times.push(performance.now() - t);
	}
	const sorted = [...times].sort((a, b) => a - b);
	const ms = (v) => v.toFixed(0).padStart(4);
	console.log(`  ${name.padEnd(44)} a step: median ${ms(sorted[Math.floor(steps / 2)])} ms   min ${ms(sorted[0])}   max ${ms(sorted[steps - 1])}`);
};

/** Every node (all selected) moved by G or dragged by one of them with the mouse, `steps` steps,
    held; `timed` prints each step's time. */
const moveSteps = async (page, how, steps, timed = false) => {
	const b = how === 'drag' ? await visibleNode(page) : null;
	const { x, y } = b ? { x: b.x + b.width / 2, y: b.y + 2 } : await centre(page);
	await page.mouse.move(x, y);
	if (b) await page.mouse.down();
	else await page.keyboard.press('g');
	const step = async (i) => {
		await page.mouse.move(x + i * 6, y + i * 2);
		await frames(page);
	};
	if (timed) await stepped(how === 'drag' ? `drag all, ${steps} steps` : `move all (G), ${steps} steps`, steps, step);
	else for (let i = 1; i <= steps; i++) await step(i);
};

export async function dense({ page }) {
	await act(page, 'open Dense Graph (1,000 nodes, 1,800 links)', () => openDense(page));
	await fps(page, 'pan (middle-drag) 10 steps', () => pan(page, 10));
	// Every node in view, drawn.
	await act(page, 'view all (Home)', async () => {
		const { x, y } = await centre(page);
		await page.mouse.move(x, y);
		await page.keyboard.press('Home');
		await quiet(page);
	});
	await fps(page, 'pan (middle-drag) 10 steps, all in view', () => pan(page, 10));
	await act(page, 'select all (A)', () => selectAll(page));
	await act(page, 'mute all (M)', async () => {
		await page.keyboard.press('m');
		await until(page, 'muting', () => document.querySelectorAll('.svelte-flow__node').length > 0 && [...document.querySelectorAll('.svelte-flow__node')].every((n) => n.querySelector('.gn--muted') || n.classList.contains('gn--muted')));
	});
	await page.waitForTimeout(600); // a step of its own, to undo below
	await act(page, 'unmute all (M)', async () => {
		await page.keyboard.press('m');
		await until(page, 'unmuting', () => !document.querySelector('.gn--muted'));
	});
	// Each undone (H189): the unmute, back to muted, then the mute. Undo leaves none selected.
	await page.waitForTimeout(600); // longer than an edit takes to become an undo step
	await act(page, 'undo the unmute (Ctrl+Z)', async () => {
		await page.keyboard.press('Control+z');
		await until(page, 'undoing the unmute', () => !!document.querySelector('.gn--muted'));
	});
	await act(page, 'undo the mute (Ctrl+Z)', async () => {
		await page.keyboard.press('Control+z');
		await until(page, 'undoing the mute', () => !document.querySelector('.gn--muted'));
	});
	// Ctrl+H on every node and its undo (H189): fewer sockets drawn, then as many again.
	await selectAll(page);
	await until(page, 'select all', () => document.querySelectorAll('.gn--selected').length > 100);
	await quiet(page);
	const sockets = await handles(page);
	await act(page, 'hide unused sockets (Ctrl+H)', async () => {
		await page.keyboard.press('Control+h');
		await until(page, 'hiding sockets', (n) => document.querySelectorAll('.svelte-flow__handle').length < n, sockets);
	});
	await page.waitForTimeout(600);
	await act(page, 'undo the hiding (Ctrl+Z)', async () => {
		await page.keyboard.press('Control+z');
		await until(page, 'undoing the hiding', (n) => document.querySelectorAll('.svelte-flow__handle').length >= n, sockets);
	});
	await selectAll(page);
	await until(page, 'select all', () => document.querySelectorAll('.gn--selected').length > 100);
	await act(page, 'move all (G) 10 steps and confirm', () => moveAll(page));
	await page.waitForTimeout(600); // longer than an edit takes to become an undo step
	await act(page, 'undo the move (Ctrl+Z)', async () => {
		const moved = await firstAt(page);
		await page.keyboard.press('Control+z');
		await until(page, 'undoing the move', (at) => (document.querySelector('.svelte-flow__node')?.getBoundingClientRect().x ?? 0) !== at, moved);
	});
	// Each step of a move on its own (H188): G, then a drag with the mouse. Undo left none selected.
	await selectAll(page);
	await until(page, 'select all', () => document.querySelectorAll('.gn--selected').length > 100);
	await moveSteps(page, 'g', 10, true);
	await act(page, 'confirm the move (Enter)', () => page.keyboard.press('Enter'));
	const was = await firstAt(page);
	await moveSteps(page, 'drag', 10, true);
	await act(page, 'let go of all', () => page.mouse.up());
	await until(page, 'the drag', (at) => (document.querySelector('.svelte-flow__node')?.getBoundingClientRect().x ?? 0) !== at, was);
	await act(page, 'save (Ctrl+S)', () => page.keyboard.press('Control+s'));
	// Ctrl+G groups and goes inside the group, so "Exit group" shows; undo takes both back.
	const inside = () => [...document.querySelectorAll('button')].some((b) => b.textContent?.includes('Exit group'));
	await act(page, 'select all and group them (Ctrl+G)', async () => {
		await page.evaluate(() => document.activeElement?.blur()); // Ctrl+S left focus elsewhere
		await selectAll(page);
		await until(page, 'select all', () => document.querySelectorAll('.gn--selected').length > 100);
		await page.keyboard.press('Control+g');
		await until(page, 'grouping', inside);
		await quiet(page);
		await page.waitForTimeout(600); // longer than an edit takes to become an undo step
	});
	await act(page, 'undo the group (Ctrl+Z)', async () => {
		// Keys go to the area the pointer is over, and the group's view change moved it away.
		const { x, y } = await centre(page);
		await page.mouse.move(x + 5, y + 5);
		await page.keyboard.press('Control+z');
		await until(page, 'undoing the group', () => ![...document.querySelectorAll('button')].some((b) => b.textContent?.includes('Exit group')));
	});
	// Back to Text Basics, so the measurements after don't come back to 1,000 nodes.
	await browse(page, 'Browse workflows', /Text Basics/);
}

const viewAll = async (page) => {
	await openDense(page);
	const { x, y } = await centre(page);
	await page.mouse.move(x, y);
	await page.keyboard.press('Home');
	await quiet(page);
};

/** For `--profile` and `--trace`: Dense Graph opened, every node in view (Home); selected,
    moved, muted. */
export const DENSE_ACTIONS = {
	denseopen: { seeds: ['dense'], ready: async () => {}, act: (page) => openDense(page) },
	denseselect: { seeds: ['dense'], ready: (page) => viewAll(page), act: (page) => selectAll(page) },
	denseview: {
		seeds: ['dense'],
		ready: (page) => openDense(page),
		act: async (page) => {
			await page.keyboard.press('Home');
			await quiet(page);
		}
	},
	densemove: {
		seeds: ['dense'],
		ready: async (page) => {
			await viewAll(page);
			await selectAll(page);
			await page.waitForTimeout(1000);
		},
		act: (page) => moveAll(page)
	},
	densedrag: {
		seeds: ['dense'],
		ready: async (page) => {
			await viewAll(page);
			await selectAll(page);
			await page.waitForTimeout(1000);
		},
		act: (page) => moveSteps(page, 'drag', 10)
	},
	densedrop: {
		seeds: ['dense'],
		ready: async (page) => {
			await viewAll(page);
			await selectAll(page);
			await page.waitForTimeout(1000);
			await moveSteps(page, 'g', 10);
		},
		act: (page) => page.keyboard.press('Enter')
	},
	denserelease: {
		seeds: ['dense'],
		ready: async (page) => {
			await viewAll(page);
			await selectAll(page);
			await page.waitForTimeout(1000);
			await moveSteps(page, 'drag', 10);
		},
		act: (page) => page.mouse.up()
	},
	densemute: {
		seeds: ['dense'],
		ready: async (page) => {
			await viewAll(page);
			await selectAll(page);
			await page.waitForTimeout(1000);
		},
		act: (page) => page.keyboard.press('m')
	},
	densemuteundo: {
		seeds: ['dense'],
		ready: async (page) => {
			await viewAll(page);
			await selectAll(page);
			await page.waitForTimeout(1000);
			await page.keyboard.press('m');
			await page.waitForTimeout(2000);
		},
		act: (page) => page.keyboard.press('Control+z')
	},
	densehide: {
		seeds: ['dense'],
		ready: async (page) => {
			await viewAll(page);
			await selectAll(page);
			await page.waitForTimeout(1000);
		},
		act: (page) => page.keyboard.press('Control+h')
	},
	densehideundo: {
		seeds: ['dense'],
		ready: async (page) => {
			await viewAll(page);
			await selectAll(page);
			await page.waitForTimeout(1000);
			await page.keyboard.press('Control+h');
			await page.waitForTimeout(2000);
		},
		act: (page) => page.keyboard.press('Control+z')
	},
	denseundo: {
		seeds: ['dense'],
		ready: async (page) => {
			await viewAll(page);
			await selectAll(page);
			await moveAll(page);
			await page.waitForTimeout(2000);
		},
		act: (page) => page.keyboard.press('Control+z')
	},
	densegroup: {
		seeds: ['dense'],
		ready: async (page) => {
			await viewAll(page);
			await selectAll(page);
			await page.waitForTimeout(1000);
		},
		act: (page) => page.keyboard.press('Control+g')
	},
	densepan: { seeds: ['dense'], ready: (page) => viewAll(page), act: (page) => pan(page, 10) }
};
