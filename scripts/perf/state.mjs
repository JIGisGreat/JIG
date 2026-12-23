/* `npm run perf -- state`: the State zone at scale (docs/graph/zones/kinds.md#state). Kept State
   keeps what it has seen as one state item, a JSON list, by Key: a thousand keys of 20
   entries, as a thousand feeds would, and one of 10,000. Times the engine listing them and
   running the zone with a small state and the big one, then State Output's sidebar showing
   them and following an automation's run every two seconds. */

import { authorization, engineCall as call } from '../scratch-env.mjs';
import { act, fps, frames, median } from './timing.mjs';
import { browse } from './app.mjs';

const ID = 'kept-state';
const KEYS = 1000;
const EACH = 20;
const BIG = 10_000;

const ids = (prefix, n) => Array.from({ length: n }, (_, i) => `${prefix}-${i}`);

/** Kept State: Seen, a JSON list kept by Key, with New joined on each run; it gives how many. */
const workflow = {
	format: 'jig.workflow',
	version: 10,
	id: ID,
	name: 'Kept State',
	root: 'root',
	groups: {
		root: {
			name: 'Kept State',
			interface: {
				inputs: [
					{ id: 'key', name: 'Key', type: 'string', default: '' },
					{ id: 'new', name: 'New', type: 'json', default: [] }
				],
				outputs: [{ id: 'count', name: 'Count', type: 'int', default: null }]
			},
			nodes: [
				{ id: 'in', type: 'core.group_input', position: [-750, 0] },
				{ id: 'si', type: 'logic.state_input', position: [-450, 0], pair: 'so', values: { seen: [] } },
				{ id: 'join', type: 'data.join_lists', position: [-150, 40] },
				{ id: 'so', type: 'logic.state_output', position: [150, 0], items: { state: [{ id: 'seen', name: 'Seen', type: 'json' }] } },
				{ id: 'len', type: 'data.list_length', position: [450, 0] },
				{ id: 'out', type: 'core.group_output', position: [700, 0] }
			],
			links: [
				{ id: 'l1', from: ['in', 'key'], to: ['si', 'key'] },
				{ id: 'l2', from: ['si', 'seen'], to: ['join', 'lists'] },
				{ id: 'l3', from: ['in', 'new'], to: ['join', 'lists'] },
				{ id: 'l4', from: ['join', 'list'], to: ['so', 'seen'] },
				{ id: 'l5', from: ['so', 'seen'], to: ['len', 'list'] },
				{ id: 'l6', from: ['len', 'length'], to: ['out', 'count'] }
			]
		}
	}
};

const run = (engine, key, n) => call(engine, 'POST', '/api/run', { workflow, inputs: { key, new: ids(`${key}-${Date.now()}`, n) } });

/** Until every run queued has ended; fails if one failed. */
async function settled(engine) {
	for (;;) {
		const { runs } = await call(engine, 'GET', '/api/queue');
		const failed = runs.find((r) => r.status === 'failed');
		if (failed) throw new Error(`A run of Kept State failed: ${JSON.stringify(failed).slice(0, 300)}`);
		if (!runs.some((r) => r.status === 'queued' || r.status === 'running')) return;
		await new Promise((r) => setTimeout(r, 100));
	}
}

/** A run's own time, from its start to its state kept, as the engine measured it. */
async function duration(engine, made) {
	for (;;) {
		const { run: r } = await call(engine, 'GET', `/api/runs/${made.run}/activity`);
		if (r.status === 'failed') throw new Error(`A run of Kept State failed: ${JSON.stringify(r).slice(0, 300)}`);
		if (r.duration_ms != null && r.status !== 'running') return r.duration_ms;
		await new Promise((r) => setTimeout(r, 20));
	}
}

/** Kept State, run for a thousand keys of 20 entries and one of 10,000, and an automation
    running it for the first feed. */
export async function stateSeed(engine) {
	await call(engine, 'PUT', `/api/workflows/${ID}`, workflow);
	const t = performance.now();
	for (let i = 0; i < KEYS; i++) await run(engine, `feed-${String(i).padStart(4, '0')}`, EACH);
	await run(engine, 'big', BIG);
	await settled(engine);
	const took = ((performance.now() - t) / 1000).toFixed(0);
	await call(engine, 'POST', '/api/automations', {
		id: 'every-few-seconds',
		name: 'Every Few Seconds',
		triggers: [],
		run: { workflow: `lib:${ID}:root` },
		inputs: { key: { kind: 'static', value: 'feed-0000' }, new: { kind: 'static', value: ['one more'] } }
	});
	return `Kept State: ${(KEYS + 1).toLocaleString('en-CA')} keys, ${KEYS} of ${EACH} entries and one of ${BIG.toLocaleString('en-CA')}, by ${KEYS + 1} runs in ${took} s`;
}

/** The engine: listing every key and the sidebar's 50, and a run with a small state and with the big one. */
export async function stateEngine({ engine }) {
	const time = async (path) => {
		const t = performance.now();
		const res = await fetch(engine + path, { headers: authorization(engine) });
		if (!res.ok) throw new Error(`GET ${path}: ${res.status}`);
		const body = await res.text();
		return [performance.now() - t, body.length];
	};
	const list = `/api/workflows/${ID}/zone-state?zone=so`;
	const [, size] = await time(list);
	await median(`list zone state (${KEYS + 1} keys, ${Math.round(size / 1024)} kB)`, 7, async () => (await time(list))[0]);
	const [, page] = await time(`${list}&limit=50`);
	await median(`list zone state, the sidebar's 50 keys (${Math.round(page / 1024)} kB)`, 7, async () => (await time(`${list}&limit=50`))[0]);
	await median(`a run, its key ${EACH} entries (its own time)`, 7, async () => duration(engine, await run(engine, 'feed-0001', 1)));
	await median(`a run, its key ${BIG.toLocaleString('en-CA')} entries (its own time)`, 7, async () => duration(engine, await run(engine, 'big', 1)));
	await median(`a run, a new key (its own time)`, 7, async () => duration(engine, await run(engine, `new-${Date.now()}`, 1)));
}

/** State Output's sidebar with every key, and following an automation's run every two seconds. */
export async function state({ page, engine }) {
	await stateEngine({ engine });
	await act(page, 'open Kept State', async () => {
		await browse(page, 'Browse workflows', /Kept State/);
		await page.locator('.svelte-flow__node[data-id="so"]').waitFor();
	});
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	if (!(await sidebar.isVisible())) await page.keyboard.press('n');
	// The sidebar keeps the tab last picked, View after Frames' step (H83).
	await sidebar.getByRole('tab', { name: 'Node', exact: true }).click();
	const shown = sidebar.locator('.zs-state');
	await act(page, `select State Output (${KEYS + 1} keys, 50 shown)`, async () => {
		await page.locator('.svelte-flow__node[data-id="so"]').getByText('State Output').click();
		await shown.nth(49).waitFor();
	});
	// Run Now, as an automation's schedule would, every two seconds (a schedule's shortest is a
	// minute): until the sidebar shows its run, as it lists its 50 keys again.
	const feed = shown.filter({ hasText: 'feed-0000' }).locator('.zs-meta');
	const runs = async () => Number((await feed.textContent()).match(/\d+/)[0]);
	let at = await runs();
	await fps(page, 'Run Now every 2 s, 10 times, sidebar following', () =>
		median('a run until the sidebar shows it', 10, async () => {
			const t = performance.now();
			await call(engine, 'POST', '/api/automations/every-few-seconds/run');
			at++;
			await page.waitForFunction(
				([el, n]) => Number(el.textContent.match(/\d+/)[0]) >= n,
				[await feed.elementHandle(), at]
			);
			await frames(page);
			const took = performance.now() - t;
			await page.waitForTimeout(Math.max(0, 2000 - took));
			return took;
		})
	);
	await act(page, `reset every key (${KEYS + 1}), confirmed`, async () => {
		await sidebar.getByRole('button', { name: 'Reset every key' }).click();
		await page.getByRole('dialog').getByRole('button', { name: 'Reset', exact: true }).click();
		await sidebar.getByText('None yet. A run that finishes keeps it.').waitFor();
	});
	await page.keyboard.press('n');
}
