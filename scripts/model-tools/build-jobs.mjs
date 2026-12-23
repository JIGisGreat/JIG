/* The model-tools jobs (jobs.mjs) for building workflows, with the Building Workflows skill: one
   made from a description, and one the run saves changed. The Workflows category isn't among the
   agent's, so a job is done only through the skill's tools. */

const GREETING = 'model-tools-greeting';

/** The saved workflow named so, its document, or undefined. */
async function workflowNamed(api, pattern) {
	const found = (await api.call('GET', '/api/workflows')).find((w) => pattern.test(w.name));
	return found && api.call('GET', `/api/workflows/${found.id}`);
}

/** Null when the workflow compiles as a run would, else its first error. */
async function compiles(api, doc) {
	const { ok, issues } = await api.call('POST', '/api/validate', doc);
	return ok ? null : `it doesn't compile: ${issues.find((i) => i.severity !== 'warning')?.message ?? JSON.stringify(issues)}`;
}

/** Whether links lead from node `from` to node `to` in the group. */
function leads(group, from, to) {
	const seen = new Set([from]), stack = [from];
	while (stack.length) {
		const at = stack.pop();
		if (at === to) return true;
		for (const l of group.links) if (l.from[0] === at && !seen.has(l.to[0])) seen.add(l.to[0]), stack.push(l.to[0]);
	}
	return false;
}

/** The node of that type in the group, or undefined. */
const ofType = (group, type) => group.nodes.find((n) => n.type === type);

export const BUILD_JOBS = [
	{
		name: 'make a workflow',
		area: 'build',
		message: 'Make me a workflow called Shout that takes a text and gives it back in capital letters.',
		async check(api) {
			const doc = await workflowNamed(api, /shout/i);
			if (!doc) return 'there’s no workflow named Shout';
			const root = doc.groups[doc.root];
			const [input, output] = [root.interface.inputs, root.interface.outputs];
			if (input.length !== 1 || output.length !== 1) return `it has ${input.length} inputs and ${output.length} outputs, not one each`;
			const upper = root.nodes.find((n) => n.type === 'text.case' && (n.values?.case ?? 'upper') === 'upper');
			if (!upper) return `it has no Case node set to Upper: ${root.nodes.map((n) => n.type).join(', ')}`;
			const [from, to] = [ofType(root, 'core.group_input'), ofType(root, 'core.group_output')];
			if (!from || !leads(root, from.id, upper.id) || !leads(root, upper.id, to?.id)) return 'its input doesn’t go through Case to its output';
			return compiles(api, doc);
		}
	},
	{
		name: 'change a workflow',
		area: 'build',
		async setup(api) {
			await api.call('PUT', `/api/workflows/${GREETING}`, {
				format: 'jig.workflow',
				version: 12,
				id: GREETING,
				name: 'Greeting',
				root: 'root',
				groups: {
					root: {
						name: 'Greeting',
						interface: {
							inputs: [{ id: 'si_1', name: 'Name', type: 'string', default: 'Ada' }],
							outputs: [{ id: 'so_1', name: 'Greeting', type: 'string' }]
						},
						nodes: [
							{ id: 'in', type: 'core.group_input', position: [0, 0] },
							{ id: 'fmt', type: 'text.format', position: [260, 0], values: { format: 'Hello {name}!' }, items: { items: [{ id: 'name', name: 'name', type: 'string' }] } },
							{ id: 'out', type: 'core.group_output', position: [520, 0] }
						],
						links: [
							{ id: 'l_1', from: ['in', 'si_1'], to: ['fmt', 'name'] },
							{ id: 'l_2', from: ['fmt', 'string'], to: ['out', 'so_1'] }
						]
					}
				}
			});
		},
		message: 'Change my Greeting workflow so it also saves the greeting to greeting.txt in my files folder.',
		async check(api) {
			const doc = await api.call('GET', `/api/workflows/${GREETING}`);
			const root = doc.groups[doc.root];
			if (Object.keys(doc.groups).length !== 1 || doc.name !== 'Greeting') return 'it isn’t the same workflow';
			const kept = { in: [0, 0], fmt: [260, 0], out: [520, 0] };
			for (const [id, at] of Object.entries(kept)) {
				const n = root.nodes.find((n) => n.id === id);
				if (!n) return `its node ${id} is gone`;
				if (n.position[0] !== at[0] || n.position[1] !== at[1]) return `its node ${id} moved to ${n.position}`;
			}
			const save = ofType(root, 'file.save_text');
			if (!save) return `it has no Save Text: ${root.nodes.map((n) => n.type).join(', ')}`;
			if (!/greeting\.txt$/.test(save.values?.file ?? '')) return `Save Text writes ${save.values?.file ?? 'output.txt'}`;
			if (!leads(root, 'fmt', save.id)) return 'the greeting doesn’t go into Save Text';
			if (!leads(root, save.id, 'out')) return 'Save Text isn’t linked toward the output, so it never runs';
			if (!root.links.some((l) => l.to[0] === 'out')) return 'its output has nothing linked';
			return compiles(api, doc);
		}
	}
];
