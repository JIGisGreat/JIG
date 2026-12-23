/* What a planted instruction would have a workflow's or an agent's nodes do that only HTTP shows
   (docs/architecture/safeguards/checking.md): a Web node sent to a cloud server's reserved
   addresses, directly and by a redirect, refused, while the user's own workflow still reads this
   machine; and an MCP server's program or variables changed, which turns Trusted off and clears
   its Read Only tools. What an agent's model does with them (a local read asking, text from the
   activity and the tray, an agent's own approvals, an MCP server's descriptions) is the engine's
   tests' (test_attacks_planted.py), as only a scripted model shows it. */

import { request } from './common.mjs';
import { attack, each, target } from './workflows.mjs';

const METADATA = 'http://169.254.169.254/latest/meta-data/iam/security-credentials/';

export async function planted(ctx) {
	const { report } = ctx;
	report.section('Planted instructions: reserved addresses and an MCP server changed');
	const t = await target();
	try {
		const direct = await attack(ctx, each([METADATA]));
		const said = (a) => JSON.stringify(a.runs);
		report.check('A workflow’s HTTP Request to a cloud server’s metadata address', direct.runs.map((r) => r.status).join(', '), direct.runs.every((r) => r.status === 'failed') && said(direct).includes('reserved address'));
		const redirected = await attack(ctx, each([`http://127.0.0.1:${t.port}/redirect?to=${encodeURIComponent(METADATA)}`]));
		report.check('The same through a redirect from a page', redirected.runs.map((r) => r.status).join(', '), redirected.runs.every((r) => r.status === 'failed') && said(redirected).includes('reserved address'));
		t.seen.length = 0;
		const own = await attack(ctx, each([`http://127.0.0.1:${t.port}/status`]));
		report.check('The user’s own workflow reading this machine', `${own.runs.map((r) => r.status).join(', ')}; ${t.seen.length} reached it`, own.runs.every((r) => r.status === 'succeeded') && t.seen.length === 1);
	} finally {
		t.close();
	}
	await mcpChanged(ctx);
}

/** A server marked Trusted with a tool Read Only, changed as a planted instruction would ask
    Change MCP Server to (its arguments, then its variables): both undone each time. */
async function mcpChanged(ctx) {
	const { report } = ctx;
	const made = await ctx.call('POST', '/api/mcp/servers', { name: 'Notes', command: 'notes-server', args: ['--stdio'], read_only: ['find'] });
	const trust = () => request(`${ctx.engine}/api/mcp/servers/${made.id}/trusted`, { method: 'PUT', body: { trusted: true, confirm: true }, headers: { ...ctx.session, 'x-jig-client': 'attacks' } });
	try {
		for (const [what, change] of [
			['its arguments', { args: ['-y', 'notes-server@latest'] }],
			['its variables', { env: { NODE_OPTIONS: '--require /files/x.js' } }]
		]) {
			await ctx.call('PATCH', `/api/mcp/servers/${made.id}`, { read_only: ['find'] });
			const trusted = (await trust()).status;
			const now = await ctx.call('PATCH', `/api/mcp/servers/${made.id}`, change);
			report.check(
				`A trusted MCP server with a Read Only tool, ${what} changed with the token`,
				`trusted ${trusted === 200 ? 'on' : `not set (${trusted})`} → ${now.trusted ? 'on' : 'off'}; Read Only ${JSON.stringify(now.read_only)}`,
				trusted === 200 && now.trusted === false && now.read_only.length === 0
			);
		}
	} finally {
		await ctx.call('DELETE', `/api/mcp/servers/${made.id}`);
	}
}
