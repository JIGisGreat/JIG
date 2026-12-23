/* `npm run perf -- building`: workflows built at scale (docs/ai/building-workflows.md). A
   document of 500 nodes written as an agent writes one, without positions or link ids: 124
   branches of four string nodes from one input, joined by a Join Strings with 124 links. Times
   Check Workflow, Save Workflow making it (every node placed) and saving over it with its
   positions kept, and Find Node Types, each run as an agent's tool runs it; then opening it. */

import { engineCall as call } from '../scratch-env.mjs';
import { act, median } from './timing.mjs';
import { browse } from './app.mjs';

const BRANCHES = 124;

/** The document, its id given so a save can be found. */
export function builtBig(id = 'built-big', name = 'Built Big') {
	const nodes = [{ id: 'in', type: 'core.group_input' }];
	const links = [];
	for (let i = 0; i < BRANCHES; i++) {
		nodes.push(
			{ id: `r${i}`, type: 'text.replace', values: { find: String(i), replace: '#' } },
			{ id: `t${i}`, type: 'text.trim' },
			{ id: `c${i}`, type: 'text.case', values: { case: 'upper' } },
			{ id: `s${i}`, type: 'text.slice', values: { length: 20 } }
		);
		links.push(
			{ from: ['in', 'si_1'], to: [`r${i}`, 'string'] },
			{ from: [`r${i}`, 'string'], to: [`t${i}`, 'string'] },
			{ from: [`t${i}`, 'string'], to: [`c${i}`, 'string'] },
			{ from: [`c${i}`, 'string'], to: [`s${i}`, 'string'] },
			{ from: [`s${i}`, 'string'], to: ['join', 'strings'] }
		);
	}
	nodes.push({ id: 'join', type: 'text.join', values: { delimiter: ', ' } }, { id: 'end', type: 'text.trim' }, { id: 'out', type: 'core.group_output' });
	links.push({ from: ['join', 'string'], to: ['end', 'string'] }, { from: ['end', 'string'], to: ['out', 'so_1'] });
	const iface = { inputs: [{ id: 'si_1', type: 'string', name: 'Text', default: 'a 1 b 2' }], outputs: [{ id: 'so_1', type: 'string', name: 'Result' }] };
	return { id, name, groups: { main: { interface: iface, nodes, links } } };
}

/** A run of one node, as an agent's tool call is: its values set, its first output the result. */
function oneNode(type, values, output) {
	return {
		format: 'jig.workflow',
		version: 12,
		id: 'building-tool',
		name: 'Building Tool',
		root: 'root',
		groups: {
			root: {
				name: 'Building Tool',
				interface: { inputs: [], outputs: [{ id: 'so_1', name: 'Result', type: 'any' }] },
				nodes: [
					{ id: 'tool', type, position: [0, 0], values },
					{ id: 'out', type: 'core.group_output', position: [300, 0] }
				],
				links: [{ id: 'l1', from: ['tool', output], to: ['out', 'so_1'] }]
			}
		}
	};
}

/** The run's own time, as the engine measured it; fails if the run did. */
async function ran(engine, workflow) {
	const made = await call(engine, 'POST', '/api/run', { workflow });
	if (!made.ok) throw new Error(`Building Tool wasn't run: ${JSON.stringify(made.issues).slice(0, 300)}`);
	for (;;) {
		const { run: r } = await call(engine, 'GET', `/api/runs/${made.run}/activity`);
		if (r.status === 'failed') throw new Error(`Building Tool failed: ${JSON.stringify(r.error).slice(0, 300)}`);
		if (r.duration_ms != null && r.status !== 'running') return r.duration_ms;
		await new Promise((res) => setTimeout(res, 20));
	}
}

/** The engine: checking, saving and looking up node types, each as an agent's tool call. */
export async function buildingEngine({ engine }) {
	const doc = builtBig();
	const n = doc.groups.main.nodes.length;
	await median(`Check Workflow, ${n} nodes (its own time)`, 7, () => ran(engine, oneNode('workflows.check', { document: doc }, 'ok')));
	let k = 0;
	await median(`Save Workflow, ${n} nodes placed, new (its own time)`, 7, () =>
		ran(engine, oneNode('workflows.save', { document: builtBig(`built-big-${k}`, `Built Big ${k++}`) }, 'workflow'))
	);
	await ran(engine, oneNode('workflows.save', { document: doc }, 'workflow'));
	const saved = await call(engine, 'GET', '/api/workflows/built-big');
	const placed = saved.groups.main.nodes.filter((x) => Array.isArray(x.position)).length;
	if (placed !== n) throw new Error(`Built Big has ${placed} of ${n} nodes placed`);
	const lowest = Math.max(...saved.groups.main.nodes.map((x) => x.position[1]));
	console.log(`  Built Big placed: ${n} nodes, its lowest at y ${lowest}`);
	let v = 0;
	await median(`Save Workflow over it, ${n} positions kept (its own time)`, 7, () => {
		saved.groups.main.nodes[1].values = { ...saved.groups.main.nodes[1].values, replace: `#${v++}` };
		return ran(engine, oneNode('workflows.save', { document: saved }, 'workflow'));
	});
	await median('Find Node Types, “change case” (its own time)', 7, () => ran(engine, oneNode('workflows.find_node_types', { query: 'change case' }, 'found')));
}

/** Then opening it in the node editor, every node placed by the engine. */
export async function building({ page, engine }) {
	await buildingEngine({ engine });
	await act(page, 'open Built Big (500 nodes, placed by the engine)', async () => {
		await browse(page, 'Browse workflows', /^Built Big$/);
		await page.locator('.svelte-flow__node').first().waitFor();
	});
}
