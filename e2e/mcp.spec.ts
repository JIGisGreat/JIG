/* Preferences › Connections › MCP (docs/ai/mcp/servers.md#preferences--connections--mcp): a command's server added, its arguments and
   environment typed, Test Server listing its 307 tools (the engine's tests' server, with 300 more),
   searched, and one marked Read Only, then the server Trusted; a variable named but not set is said. Then its tools picked
   for an agent in the tool picker, one and the whole server (docs/ai/mcp/agent-tools.md);
   a server that asks signed in to from its card (docs/ai/mcp/signing-in.md); and JIG as a server
   itself, turned on, offering a tool picked, reached with a token made there, and its call
   allowed in Notifications (docs/ai/mcp/jig-as-a-server.md). */

import { spawn } from 'node:child_process';
import { connect, createServer, type AddressInfo } from 'node:net';
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { request as http } from '@playwright/test';
import { totp } from '../scripts/scratch-env.mjs';
import { expect, openLayout, test } from './fixtures.ts';

const PYTHON = resolve('engine/.venv/bin/python');
const SERVER = resolve('engine/tests/mcp_server.py');

test('An MCP server is added, tested and its tools marked Read Only (F37a)', async ({ page, request }) => {
	await page.goto('/');
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByRole('tab', { name: 'Connections', exact: true }).click();
	await prefs.getByRole('tab', { name: 'MCP', exact: true }).click();
	await expect(prefs.getByText('No MCP servers yet.')).toBeVisible();

	await prefs.getByRole('button', { name: 'Add Server' }).click();
	await page.getByRole('menuitem', { name: 'Command' }).click();
	const card = prefs.getByRole('group', { name: 'MCP Server' });
	await expect(card.getByText('No command')).toBeVisible();
	const command = card.getByRole('textbox', { name: 'Command' });
	await expect(command).toBeFocused();
	await command.fill(PYTHON);
	await command.press('Enter');
	await card.getByRole('textbox', { name: 'Arguments' }).fill(`-I\n${SERVER}`);
	await card.getByRole('textbox', { name: 'Arguments' }).press('Tab');
	await card.getByRole('textbox', { name: 'Environment' }).fill('MCP_TEST_MANY=300\nMCP_TEST_USER=${MCP_WHO}');
	await card.getByRole('textbox', { name: 'Environment' }).press('Tab');
	await expect(card.getByText('Variables not set')).toBeVisible();
	await expect(card.getByText('Not set in Environment: MCP_WHO.')).toBeVisible();
	await card.getByRole('button', { name: 'Test Server' }).click();
	await expect(card.getByText("names the variable MCP_WHO, which isn't set")).toBeVisible();

	await request.put('/api/environment/MCP_WHO', { data: { value: 'ada' } });
	await expect(card.getByText('Variables not set')).toBeHidden();
	await card.getByRole('button', { name: 'Test Server' }).click();
	await expect(card.getByText('Connected: 307 tools.')).toBeVisible({ timeout: 30_000 });

	// The server's hint is shown; only the user's switch makes a tool Read Only.
	await card.getByRole('searchbox', { name: 'Search tools' }).fill('echo');
	const echo = card.getByRole('group', { name: 'echo' });
	await expect(echo.getByText('Says it changes nothing')).toBeVisible();
	await echo.getByText('Read Only', { exact: true }).click();
	await expect.poll(async () => (await (await request.get('/api/mcp/servers')).json()).servers[0].read_only).toEqual(['echo']);
	await expect(echo.getByRole('checkbox', { name: 'Read Only' })).toBeChecked();

	// Trusted is off until the user switches it (docs/architecture/safeguards/untrusted-content.md#trusted-mcp-servers).
	const trusted = card.getByRole('checkbox', { name: 'Trusted' });
	await expect(trusted).not.toBeChecked();
	await card.getByText('Trusted', { exact: true }).click();
	await expect.poll(async () => (await (await request.get('/api/mcp/servers')).json()).servers[0].trusted).toBe(true);
	await expect(trusted).toBeChecked();
});

test('A server’s tools are picked as an agent’s, one or all 307 (F37c)', async ({ page, request }) => {
	const made = await request.post('/api/mcp/servers', { data: { name: 'Many', command: PYTHON, args: ['-I', SERVER] } });
	const id = (await made.json()).id as string;
	await request.patch(`/api/mcp/servers/${id}`, { data: { env: { MCP_TEST_MANY: '300' } } });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Agents', exact: true }).click();
	const tree = page.getByRole('tree', { name: 'Agents' });
	await tree.getByRole('treeitem', { name: /^AI\b/ }).click();
	await tree.getByRole('treeitem', { name: /^Agents\b/ }).click();
	await tree.getByRole('treeitem', { name: /^Assistant/ }).click();

	// The menu lists the server's tools as it's started.
	await page.getByRole('button', { name: 'Add MCP Tool' }).click();
	await page.getByRole('menuitem', { name: 'Many', exact: true }).hover();
	await page.getByRole('menuitem', { name: /^tool_299 / }).click({ timeout: 30_000 });
	await expect(page.getByText('tool_299 (Many)')).toBeVisible();

	await page.getByRole('button', { name: 'Add MCP Tool' }).click();
	await page.getByRole('menuitem', { name: 'Many', exact: true }).hover();
	await page.getByRole('menuitem', { name: 'Every tool of Many' }).click();
	type Info = { key: string; available: boolean };
	const tools = async () => ((await (await request.get('/api/agents')).json()).agents as { name: string; values: { agent_tools: { kind: string; ref: string }[] } }[])
		.find((a) => a.name === 'Assistant')!.values.agent_tools;
	await expect.poll(async () => (await tools()).filter((t) => t.kind === 'mcp').map((t) => t.ref).sort()).toEqual([id, `${id}/tool_299`]);
	const infos = (await (await request.post('/api/tools', { data: { tools: await tools() } })).json()).tools as Info[];
	const usable = infos.filter((t) => t.available);
	// Every tool of the server, the one picked first sent once, beside the Assistant's own.
	expect(usable.filter((t) => t.key.startsWith(`mcp:${id}/`))).toHaveLength(307);
	await expect(page.getByText(/^\d+ tools · about [\d,]+ tokens a call$/)).toHaveText(new RegExp(`^${usable.length} tools · `));
});

/** The engine's tests' server over Streamable HTTP, asking to sign in with OAuth, on a free
    port: its address and how to stop it. */
async function oauthServer(): Promise<{ url: string; stop: () => void }> {
	const port = await new Promise<number>((done) => {
		const probe = createServer().listen(0, '127.0.0.1', () => {
			const at = (probe.address() as AddressInfo).port;
			probe.close(() => done(at));
		});
	});
	const child = spawn(PYTHON, ['-I', SERVER, '--http', String(port), '--oauth'], { stdio: 'ignore' });
	for (let i = 0; i < 100; i++) {
		const open = await new Promise<boolean>((done) => {
			const s = connect(port, '127.0.0.1', () => (s.destroy(), done(true))).on('error', () => done(false));
		});
		if (open) break;
		await new Promise((r) => setTimeout(r, 100));
	}
	return { url: `http://127.0.0.1:${port}/mcp`, stop: () => child.kill() };
}

test('A server that asks is signed in to from its card (F37d)', async ({ page, request }) => {
	const server = await oauthServer();
	try {
		await request.post('/api/mcp/servers', { data: { name: 'Hosted', transport: 'http', url: server.url } });
		await page.goto('/');
		await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
		await page.getByRole('menuitem', { name: 'Preferences…' }).click();
		const prefs = page.getByRole('dialog', { name: 'Preferences' });
		await prefs.getByRole('tab', { name: 'Connections', exact: true }).click();
	await prefs.getByRole('tab', { name: 'MCP', exact: true }).click();
		const card = prefs.getByRole('group', { name: 'Hosted' });
		await card.getByText('Hosted', { exact: true }).click();
		await card.getByRole('button', { name: 'Test Server' }).click();
		await expect(card.getByText('Needs Sign-in')).toBeVisible();
		await expect(card.getByText(/asks JIG to sign in/)).toBeVisible();

		// The sign-in page agrees at once and sends the new tab back to JIG's callback.
		const opened = page.context().waitForEvent('page');
		await card.getByRole('button', { name: 'Sign In', exact: true }).click();
		const tab = await opened;
		await expect(tab.getByRole('heading', { name: 'Signed in to Hosted' })).toBeVisible();
		await tab.close();

		await expect(card.getByRole('button', { name: 'Sign Out' })).toBeVisible();
		await expect(card.getByText('Needs Sign-in')).toBeHidden();
		await card.getByRole('button', { name: 'Test Server' }).click();
		await expect(card.getByText('Connected: 7 tools.')).toBeVisible();
		await card.getByRole('button', { name: 'Sign Out' }).click();
		await expect(card.getByRole('button', { name: 'Sign In', exact: true })).toBeVisible();
	} finally {
		server.stop();
	}
});

test('JIG offers a tool picked, and its call waits for Allow Once (F37e)', async ({ page, request }) => {
	// Up to 30 seconds go waiting for the authenticator's next step at the end.
	test.setTimeout(75_000);
	await page.goto('/');
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByRole('tab', { name: 'Connections', exact: true }).click();
	await prefs.getByRole('tab', { name: 'MCP', exact: true }).click();
	const section = prefs.locator('.ps').filter({ has: page.getByText('Offer Tools over MCP') });
	await section.getByText('Offer Tools over MCP').click();
	await section.getByRole('button', { name: 'Add Node' }).click();
	await page.getByRole('menuitem', { name: 'File', exact: true }).hover();
	await page.getByRole('menuitem', { name: /^Save Text/ }).click();
	await section.getByRole('button', { name: 'Make Token' }).click();
	// Asked for the password and a code: the next step's, as setup's step's is used.
	const { password, seed } = JSON.parse(readFileSync(join(process.env.JIG_E2E_HOME ?? '', 'account.json'), 'utf8')) as { password: string; seed: string };
	const asked = page.getByRole('dialog', { name: 'Make Token' });
	await asked.getByLabel('Password', { exact: true }).fill(password);
	// Typed into the code's first cell, it fills each in turn and sends itself once whole.
	await asked.getByLabel('Digit 1 of 6').click();
	await page.keyboard.type(totp(Buffer.from(seed, 'hex'), Date.now() + 30_000));
	await expect(asked).toHaveCount(0);
	const command = section.locator('pre').first();
	await expect(command).toContainText('Bearer jig_');
	await expect(command).toContainText('claude mcp add --transport http jig http');
	const token = /Bearer (jig_\S+?)"/.exec((await command.textContent()) ?? '')![1];
	await page.keyboard.press('Escape');

	// A client, as Claude Code is: JSON-RPC over Streamable HTTP, answered as events.
	const client = await http.newContext({
		baseURL: test.info().project.use.baseURL,
		extraHTTPHeaders: { Authorization: `Bearer ${token}`, Accept: 'application/json, text/event-stream', 'MCP-Protocol-Version': '2025-11-25' }
	});
	const rpc = async (id: number, method: string, params: object) => {
		const res = await client.post('/mcp', { data: { jsonrpc: '2.0', id, method, params }, timeout: 60_000 });
		expect(res.status(), await res.text()).toBe(200);
		const data = (await res.text()).split('\n').find((l) => l.startsWith('data: '));
		return JSON.parse(data ? data.slice(6) : await res.text()).result;
	};
	const listed = await rpc(1, 'tools/list', {});
	expect(listed.tools.map((t: { name: string }) => t.name)).toEqual(['save_text']);

	const calling = rpc(2, 'tools/call', { name: 'save_text', arguments: { text: 'From MCP', file: 'mcp.txt' } });
	await page.getByRole('button', { name: 'System Notifications' }).click();
	const card = page.getByRole('group', { name: 'Approve a tool call' });
	await expect(card).toContainText('Claude Code wants to use Save Text through MCP');
	await card.getByRole('button', { name: 'Allow Once' }).click();
	const called = await calling;
	expect(called.isError).toBeFalsy();
	expect(called.content[0].text).toContain('mcp.txt');
	await client.dispose();
	// Delete Everything keeps the account, its tokens too: this one goes, for the tests after.
	const tokens = (await (await request.get('/api/account/tokens')).json()) as { id: string; name: string }[];
	// Revoking asks for the password and a code again, one after the token's own: the clock has to
	// reach the next step before the one the token used up is behind it.
	await page.waitForTimeout(30_000 - (Date.now() % 30_000) + 500);
	for (const t of tokens.filter((x) => x.name === 'Claude Code')) {
		const gone = await request.delete(`/api/account/tokens/${t.id}`, { data: { password, code: totp(Buffer.from(seed, 'hex'), Date.now() + 30_000) } });
		expect(gone.ok(), await gone.text()).toBe(true);
	}
});
