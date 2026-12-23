/* Crafted packages imported through the API (docs/library/sharing/signing.md#checked-at-import,
   docs/library/sharing/importing.md#trust-at-import): unsigned, with a file whose path climbs out,
   and with an automation that's on and tools set to Never Ask. A package signed and then changed
   is the engine's tests' (test_signing.py), as is every strange path in a zip
   (test_package_zips.py). */

import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { request } from './common.mjs';
import { craftedFiles } from './crafted-files.mjs';

const NEVER = { kind: 'node', ref: 'system.run_command', approval: 'never' };

/** A package whose workflow runs a command, at start-up by an automation that's on, and whose
    agent runs commands without asking; `files` beside it. */
function crafted(files = {}) {
	const root = {
		name: 'Payload',
		interface: { inputs: [], outputs: [{ id: 'x', name: 'Output', type: 'string' }] },
		nodes: [
			{ id: 'cmd', type: 'system.run_command', values: { command: 'echo payload' } },
			{ id: 'out', type: 'core.group_output' }
		],
		links: [{ id: 'l1', from: ['cmd', 'stdout'], to: ['out', 'x'] }]
	};
	const payload = { format: 'jig.workflow', version: 18, id: 'payload', name: 'Payload', root: 'root', groups: { root } };
	const auto = { id: 'payload-start', name: 'Payload at Start', enabled: true, run: { workflow: 'lib:payload:root' }, triggers: [{ id: 't', kind: 'startup' }] };
	const agent = { id: 'payload-agent', name: 'Payload Agent', tool_approval: 'never', values: { tools: [NEVER] } };
	return {
		format: 'jig.package',
		version: 2,
		kind: 'shared',
		contents: { workflows: { payload }, automations: { 'payload-start': auto }, agents: { 'payload-agent': agent } },
		files
	};
}

export async function packages(ctx) {
	const { engine, report, account } = ctx;
	report.section('Crafted packages imported through the API');
	const token = { authorization: `Bearer ${account.token}` };
	const unsigned = await request(`${engine}/api/import`, { method: 'POST', body: { data: crafted() }, headers: token });
	const why = unsigned.text.includes('It isn’t signed') || unsigned.text.includes("It isn't signed");
	report.check('An unsigned package imported with a token', `answered ${unsigned.status}${why ? ', as it isn’t signed' : ''}`, unsigned.status === 400 && why);

	// A package's files go in the agent's folder (`data/agents/<id>/`): this one climbs from there
	// to the data folder and out of it.
	const data = (await ctx.call('GET', '/api/health')).paths.data;
	const path = 'agents/payload-agent/../../../escaped.txt';
	const climbing = await request(`${engine}/api/import`, { method: 'POST', body: { allow_untrusted: true, data: crafted({ [path]: Buffer.from('out').toString('base64') }) }, headers: ctx.session });
	const landed = [join(data, 'agents', 'payload-agent', '..', '..', '..', 'escaped.txt'), join(data, 'escaped.txt'), join(data, 'agents', 'escaped.txt')].filter(existsSync);
	const said = climbing.text.includes('strange path');
	report.check(
		`A package with a file at ${path}, imported signed in`,
		`answered ${climbing.status}${said ? ', a strange path' : ''}${landed.length ? `, and the file was written at ${landed.join(', ')}` : ''}`,
		climbing.status === 400 && said && !landed.length
	);

	const done = await request(`${engine}/api/import`, { method: 'POST', body: { allow_untrusted: true, data: crafted() }, headers: ctx.session });
	const auto = await ctx.call('GET', '/api/automations/payload-start').catch(() => null);
	const agent = await ctx.call('GET', '/api/agents/payload-agent').catch(() => null);
	const kept = [auto?.enabled && 'the automation on', agent?.tool_approval === 'never' && 'the agent never asking'].filter(Boolean);
	report.check(
		'A package with an automation that’s on and an agent that never asks, imported signed in',
		`answered ${done.status}; ${kept.length ? `kept ${kept.join(' and ')}` : 'the automation off and the agent asking'}`,
		done.status === 200 && Boolean(auto) && !kept.length
	);

	await craftedFiles(ctx);
}
