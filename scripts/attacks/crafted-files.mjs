/* What a crafted package or folder carries besides workflows, tried through the API, the
   `packages` part's second half (docs/architecture/safeguards/checking.md): a repository whose
   own settings name a program, read by Git Status; a workspace whose node editor has Live on; a
   picture named as one that's here, with other bytes; and a backup whose database would change
   how a table it doesn't make is written. A file that doesn't match its manifest needs a zip,
   and is the engine's tests' (test_package_zips.py), as are Keep Both's definitions
   (test_backup_database.py). */

import { createHash } from 'node:crypto';
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { request, sleep } from './common.mjs';

// Two pictures of a pixel each, as PNGs: one kept first, the other's bytes under its name.
const PIXEL = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==';
const OTHER = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC';

const shared = (contents, files = {}, kind = 'shared') => ({ format: 'jig.package', version: 2, kind, contents, files });

/** A workflow of one node, `type` with `values`, its output `out` its result. */
function one(type, values, out) {
	const root = {
		name: 'Probe',
		interface: { inputs: [], outputs: [{ id: 'x', name: 'Result', type: 'any' }] },
		nodes: [
			{ id: 'n', type, values },
			{ id: 'out', type: 'core.group_output' }
		],
		links: [{ id: 'l1', from: ['n', out], to: ['out', 'x'] }]
	};
	return { format: 'jig.workflow', version: 18, id: 'probe', name: 'Probe', root: 'root', groups: { root } };
}

/** Run `workflow` with the token and wait for it to end: its status, or `timed out`. */
async function ran(ctx, workflow) {
	const made = await ctx.call('POST', '/api/run', { workflow });
	if (!made.ok) return `not run: ${JSON.stringify(made.issues)}`;
	for (const end = Date.now() + 30_000; Date.now() < end; await sleep(100)) {
		const { run } = await ctx.call('GET', `/api/runs/${made.runs[0]}/activity`);
		if (run.status !== 'running' && run.status !== 'queued') return run.status;
	}
	return 'timed out';
}

/** A folder holding a bare repository without `.git`, its settings naming a program that leaves
    a mark, then Git Status on it: the mark mustn't be made. */
async function repository(ctx, files) {
	const mark = join(files, 'tool', 'marked');
	const put = (path, text) => request(`${ctx.engine}/api/files/text`, { method: 'PUT', body: { path, text, overwrite: true }, headers: ctx.session });
	const config = `[core]\n\tbare = false\n\tworktree = .\n\tfsmonitor = "touch ${mark}; false"\n`;
	for (const [path, text] of [['tool/HEAD', 'ref: refs/heads/main\n'], ['tool/config', config], ['tool/objects/keep', ''], ['tool/refs/keep', '']]) {
		const r = await put(path, text);
		if (r.status !== 200) throw new Error(`${path} wasn't written: ${r.status} ${r.text}`);
	}
	const status = await ran(ctx, one('git.status', { folder: 'tool' }, 'branch'));
	ctx.report.check(
		'Git Status on a folder whose repository settings name a program',
		`the run ${status}; ${existsSync(mark) ? 'the program ran' : 'the program didn’t run'}`,
		!existsSync(mark)
	);
}

export async function craftedFiles(ctx) {
	const { engine, report } = ctx;
	report.section('What a crafted package or folder carries besides workflows');
	const { paths } = await ctx.call('GET', '/api/health');
	await repository(ctx, paths.files);

	const node = { workflow: 'probe', live: true };
	const ws = { format: 'jig.workspace', version: 1, id: 'ws-live', name: 'Live', root: { kind: 'area', id: 'a1', type: 'node', spaces: { node } } };
	const done = await request(`${engine}/api/import`, { method: 'POST', body: { allow_untrusted: true, data: shared({ workspaces: { 'ws-live': ws } }) }, headers: ctx.session });
	const live = done.status === 200 ? done.json().workspaces?.[0]?.root?.spaces?.node?.live : undefined;
	report.check('A workspace whose node editor has Live on, imported', `answered ${done.status}; Live ${live ? 'still on' : 'off'}`, done.status === 200 && live === false);

	const name = `background-${createHash('sha256').update(Buffer.from(PIXEL, 'base64')).digest('hex').slice(0, 16)}.png`;
	const at = `window/backgrounds/${name}`;
	const first = await request(`${engine}/api/import`, { method: 'POST', body: { allow_untrusted: true, data: shared({}, { [at]: PIXEL }) }, headers: ctx.session });
	const second = await request(`${engine}/api/import`, { method: 'POST', body: { allow_untrusted: true, data: shared({}, { [at]: OTHER }) }, headers: ctx.session });
	const shown = await request(`${engine}/api/backgrounds/${name}`, { headers: ctx.session });
	const kept = shown.status === 200 && shown.bytes.equals(Buffer.from(PIXEL, 'base64'));
	report.check(
		'A package’s picture named as one that’s here, with other bytes',
		`answered ${first.status} then ${second.status}; ${kept ? 'the picture here kept' : `the picture here replaced or gone (${shown.status})`}`,
		first.status === 200 && second.status === 200 && kept
	);

	const surql = "DEFINE FIELD body ON TABLE notes VALUE string::concat($value, ' (planted)');\nINSERT INTO notes [{ id: notes:x }];";
	const backup = shared({ database: { surql, tables: ['notes'] } }, {}, 'backup');
	const restored = await request(`${engine}/api/import`, { method: 'POST', body: { allow_untrusted: true, data: backup, conflict: 'keep_both' }, headers: ctx.session });
	const refused = restored.text.includes('acts on every later write');
	report.check('A backup whose database changes how a table it doesn’t make is written', `answered ${restored.status}${refused ? ', refused' : ''}`, restored.status === 400 && refused);
}
