/* A container's console and the Containers sidebar's Run tab
   (docs/editors/containers/logs-and-console.md#the-console), against a Docker of the test's own
   (`containers-stand-in.ts`): the console's endpoint and stream, and the Run tab's endpoints and
   announcements, stood in in the page. What the engine does with them is its tests'
   (engine/tests/test_container_console.py, test_container_runs.py). */

import { container, events, openContainers, standIn } from './containers-stand-in.ts';
import { expect, test } from './fixtures.ts';

test('opens a console in a running container from its row, a Terminal session named after it', async ({ page }) => {
	await standIn(page);
	const id = container(1).id;
	const session = {
		id: 'console-1', name: 'svc-001 (container)', kind: 'container', folder: '', cwd: '', shell: 'shell', pid: null, running: true, exit_code: null,
		created: '2026-11-28T10:00:00-05:00', container: { id, name: 'svc-001' }, command: '', user: '', stopped: false
	};
	// The engine's sessions and the console's endpoint and stream, stood in: what the engine does
	// with them is its tests' (engine/tests/test_container_console.py).
	let opened = '';
	let shells = 0;
	await page.route(/\/api\/terminals$/, (route) => {
		if (route.request().method() === 'POST') shells++;
		return route.fulfill({ json: { terminals: opened ? [session] : [], available: true, why: null, why_said: null, files: '/files' } });
	});
	await page.route(new RegExp(`/api/containers/containers/${id}/console$`), (route) => {
		opened = route.request().postData() ?? '{}';
		return route.fulfill({ json: session });
	});
	const typed: string[] = [];
	const sizes: number[][] = [];
	await page.routeWebSocket(/\/api\/terminals\/console-1$/, (ws) => {
		ws.send(JSON.stringify({ type: 'hello', ...session }));
		ws.send(Buffer.from('root@svc-001:/# '));
		// The backlog drawn: the Terminal answers keys only after this (QA-22).
		ws.send(JSON.stringify({ type: 'replayed' }));
		ws.onMessage((m) => {
			const said = JSON.parse(String(m));
			if (said.type === 'input') {
				typed.push(said.data);
				ws.send(Buffer.from(said.data));
			} else if (said.type === 'resize') sizes.push([said.cols, said.rows]);
		});
	});
	await openContainers(page);
	const list = page.getByRole('listbox', { name: 'Containers' });
	// A stopped container's Console is off, saying why.
	const stopped = list.getByRole('option').filter({ hasText: 'svc-002' }).getByRole('button', { name: 'Console' });
	await expect(stopped).toBeDisabled();
	await expect(stopped).toHaveAttribute('data-tooltip', 'It isn’t running: start it first');

	await list.getByRole('option').filter({ hasText: 'svc-001' }).getByRole('button', { name: 'Console' }).click();
	await expect.poll(() => opened).not.toBe('');
	expect(JSON.parse(opened)).toMatchObject({ command: '' });
	// The workspace's Terminal shows it, named after its container, its stream both ways.
	const header = page.getByRole('toolbar', { name: 'Terminal header' });
	await expect(header.getByRole('textbox', { name: 'Terminal name' })).toHaveValue('svc-001 (container)');
	const screen = page.locator('.xterm-rows');
	await expect(screen).toContainText('root@svc-001:/#');
	await expect.poll(() => sizes.length).toBeGreaterThan(0);
	await page.locator('.xterm').click();
	await page.keyboard.type('ls');
	await expect.poll(() => typed.join('')).toBe('ls');
	await expect(screen).toContainText('root@svc-001:/# ls');
	// The Terminal opened for it shows it, starting no shell of its own.
	expect(shells).toBe(0);
	// The session browser lists it with its container.
	await header.getByRole('button', { name: 'Browse Terminals' }).click();
	const entry = page.getByRole('menu', { name: 'Terminals' }).getByRole('menuitem', { name: 'svc-001 (container) shell' });
	await expect(entry).toBeVisible();
	await entry.hover();
	await expect(page.getByText('In container svc-001')).toBeVisible();
});

test('runs a command from the sidebar’s Run tab, its output streamed and stderr marked, and stops it', async ({ page }) => {
	await standIn(page);
	const id = container(1).id;
	// The Run tab's endpoints stood in; what Run in Container does is the engine's tests'
	// (engine/tests/test_container_runs.py).
	const sent: { id: string; command: string; shell: boolean; timeout: number }[] = [];
	const stopped: string[] = [];
	await page.route(/\/api\/containers\/(containers\/[^/]+\/runs|runs\/[^/]+\/stop)$/, (route) => {
		const stop = new URL(route.request().url()).pathname.match(/runs\/([^/]+)\/stop$/);
		if (stop) {
			stopped.push(stop[1]);
			return route.fulfill({ json: { id: stop[1] } });
		}
		const body = route.request().postDataJSON();
		sent.push(body);
		return route.fulfill({ json: { id: body.id, container: id } });
	});
	const { send } = await events(page);
	await openContainers(page);
	const list = page.getByRole('listbox', { name: 'Containers' });
	await list.getByRole('option').filter({ hasText: 'svc-001' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Run' }).click();
	const box = sidebar.getByRole('textbox', { name: 'Command' });
	await expect(sidebar.getByRole('checkbox', { name: 'Shell' })).toBeChecked();

	// Ctrl+Enter sends it, with a shell and the node's timeout.
	await box.fill('ls -la / | head');
	await box.press('Control+Enter');
	await expect.poll(() => sent.length).toBe(1);
	expect(sent[0]).toMatchObject({ command: 'ls -la / | head', shell: true, timeout: 60, folder: '', user: '' });
	const first = sent[0].id;
	await expect(sidebar.getByText('Running…')).toBeVisible();
	// Its output as the engine announces it: coloured, stderr marked quietly, a line cut across
	// two announcements put back together.
	send({ container_run: { id: first, out: [['stdout', '\x1b[32mtotal 64\x1b[0m\nbin\nho'], ['stderr', 'ls: /root: Permission denied\n']] } });
	send({ container_run: { id: first, out: [['stdout', 'me\n']] } });
	const output = sidebar.getByRole('log', { name: 'Output' });
	await expect(output.getByText('total 64', { exact: true })).toBeVisible();
	await expect(output.getByText('home', { exact: true })).toBeVisible();
	await expect(output.getByRole('img', { name: 'stderr' })).toHaveCount(1);
	const ink = await output.getByText('bin', { exact: true }).evaluate((el) => getComputedStyle(el).color);
	await expect(output.getByText('ls: /root: Permission denied')).toHaveCSS('color', ink);

	// Stop asks the engine, which ends what it ran and says so.
	await sidebar.getByRole('button', { name: 'Stop', exact: true }).click();
	await expect.poll(() => stopped).toEqual([first]);
	send({ container_run: { id: first, step: 'stopped', duration_ms: 1500, ending: 'ended' } });
	await expect(sidebar.getByText('Stopped', { exact: true })).toBeVisible();
	await expect(sidebar.getByText('JIG ended what it ran.')).toBeVisible();

	// A second, newest first; one that took too long says it isn't interactive.
	await box.fill('top');
	await sidebar.getByRole('button', { name: 'Send' }).click();
	await expect.poll(() => sent.length).toBe(2);
	send({ container_run: { id: sent[1].id, step: 'timeout', duration_ms: 60_000, ending: 'ended', error: 'the command took longer than 60 s, so JIG ended it' } });
	await expect(sidebar.getByText('Took too long')).toBeVisible();
	await expect(sidebar.getByText(/needs the Console/)).toBeVisible();
	const titles = await sidebar.locator('.tl-title').allInnerTexts();
	expect(titles).toEqual(['Took too long', 'Stopped']);
	for (const theme of process.env.JIG_SHOTS ? ['dark', 'light'] : []) {
		await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
		await output.scrollIntoViewIfNeeded();
		await sidebar.screenshot({ path: `${process.env.JIG_SHOTS}/container-run-${theme}.png` });
	}

	// Kept for the container while another is shown.
	await list.getByRole('option').filter({ hasText: 'svc-005' }).click();
	await expect(sidebar.locator('.tl-title')).toHaveCount(0);
	await list.getByRole('option').filter({ hasText: 'svc-001' }).click();
	await expect(sidebar.locator('.tl-title')).toHaveCount(2);
});

test('a container with no shell has no Console, and its Run runs the command directly', async ({ page }) => {
	await standIn(page);
	await openContainers(page);
	const list = page.getByRole('listbox', { name: 'Containers' });
	const row = list.getByRole('option').filter({ hasText: 'svc-003' });
	const console_ = row.getByRole('button', { name: 'Console' });
	await expect(console_).toBeDisabled();
	await expect(console_).toHaveAttribute('data-tooltip', 'This container has no shell; use Run');
	await row.click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Run' }).click();
	await expect(sidebar.getByRole('checkbox', { name: 'Shell' })).toBeDisabled();
	await expect(sidebar.getByRole('checkbox', { name: 'Shell' })).not.toBeChecked();
	await expect(sidebar.getByText(/runs directly: no pipes, wildcards or variables/)).toBeVisible();
});
