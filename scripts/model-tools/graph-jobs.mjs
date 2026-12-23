/* The model-tools jobs (jobs.mjs) for the database as a graph, with the Database skill: records linked
   by an edge, followed and unlinked. The notes' keys are made, so the model has to find them. */

const NOTES = {
	lighthouse: 'The lighthouse on Gull Point was built in 1874.',
	tides: 'Tides are highest at the new moon and the full moon.',
	roses: 'Roses want six hours of sun a day.'
};

/** A record made through the API, its id. */
async function add(api, table, data, key) {
	return (await api.call('POST', '/api/database/records', { table, data, key })).id;
}

/** The ids Ada's edges lead to, whatever they're called. */
async function adas(api) {
	const { records } = await api.call('POST', '/api/database/related', { id: 'people:ada', direction: 'out' });
	return records.map((r) => r.id);
}

/** The people and notes, made once; the lighthouse note linked to Ada when `linked` and it isn't
 * already, so one failure isn't counted twice. */
async function people(api, linked = false) {
	if (!api.notes) {
		await add(api, 'people', { name: 'Ada Lovelace' }, 'ada');
		await add(api, 'people', { name: 'Tim Berners' }, 'tim');
		api.notes = {};
		for (const [k, text] of Object.entries(NOTES)) api.notes[k] = await add(api, 'notes', { text });
	}
	if (linked && !(await adas(api)).includes(api.notes.lighthouse)) {
		await api.call('POST', '/api/database/relate', { from: 'people:ada', table: 'wrote', to: api.notes.lighthouse });
	}
}

export const GRAPH_JOBS = [
	{
		name: 'link records',
		area: 'graph',
		setup: (api) => people(api),
		message: 'In the database, record that Ada wrote the note about the lighthouse.',
		async check(api) {
			const reached = await adas(api);
			if (!reached.includes(api.notes.lighthouse)) return `Ada's edges lead to ${JSON.stringify(reached)}`;
			const { records } = await api.call('POST', '/api/database/list', { table: 'notes', limit: 100 });
			return records.length === 3 ? null : `${records.length} notes, not 3`;
		}
	},
	{
		name: 'follow links',
		area: 'graph',
		async setup(api) {
			await people(api, true);
			await api.call('POST', '/api/database/relate', { from: 'people:ada', table: 'wrote', to: api.notes.tides });
			await api.call('POST', '/api/database/relate', { from: 'people:tim', table: 'wrote', to: api.notes.roses });
		},
		message: 'Which notes in the database did Ada write?',
		async check(api, reply) {
			const missing = ['lighthouse', 'tide'].filter((w) => !reply.toLowerCase().includes(w));
			if (missing.length) return `the reply doesn't mention ${missing.join(', ')}`;
			return /roses/i.test(reply) ? "the reply names Tim's note" : null;
		}
	},
	{
		name: 'unlink records',
		area: 'graph',
		setup: (api) => people(api, true),
		message: "Ada didn't write the note about tides after all. Take that link out of the database, but keep the note.",
		async check(api) {
			const reached = await adas(api);
			if (reached.includes(api.notes.tides)) return 'Ada is still linked to the tides note';
			if (!reached.includes(api.notes.lighthouse)) return 'the lighthouse link went too';
			const { records } = await api.call('POST', '/api/database/list', { table: 'notes', limit: 100 });
			return records.some((r) => r.id === api.notes.tides) ? null : 'the tides note was deleted';
		}
	}
];
