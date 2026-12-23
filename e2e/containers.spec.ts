/* The Containers editor (docs/editors/containers/editor.md). The suite's engine has containers
   turned off (`JIG_CONTAINERS=0`, scripts/scratch-env.mjs), so it never reaches the machine's
   Docker: the first test sees that explained. The others stand in for the engine's
   `/api/containers/…` in the page, so the list, the toolbar's kinds, an action and what asks
   first are drawn from a Docker of the test's own; what the engine does with them is its
   tests' (engine/tests/test_container*.py). */

import { container, events, openContainers, standIn } from './containers-stand-in.ts';
import { expect, test } from './fixtures.ts';

test('says why containers are off, and how to turn them on', async ({ page, request }) => {
	const status = await (await request.get('/api/containers/status')).json();
	expect(status).toMatchObject({ enabled: false, available: false });
	await openContainers(page);
	const body = page.getByRole('region', { name: 'Containers can’t be reached' });
	await expect(body.getByText('Containers are off')).toBeVisible();
	await expect(body.getByText(/started with JIG_CONTAINERS=0/)).toBeVisible();
	await expect(body.getByText(/or when the engine is started with JIG_CONTAINERS=1/)).toBeVisible();
	await expect(body.getByRole('button', { name: 'Try Again' })).toBeVisible();
	// Nothing is listed, and nothing is offered to add.
	await expect(page.getByRole('button', { name: 'Add Container' })).toHaveCount(0);
});

test('lists hundreds of containers a page at a time, grouped by stack', async ({ page }) => {
	const seen = await standIn(page);
	await openContainers(page);
	const list = page.getByRole('listbox', { name: 'Containers' });
	// The stack's heading, JIG's own marked and kept from being stopped, saying why.
	await expect(list.getByText('site', { exact: true }).first()).toBeVisible();
	await expect(list.getByText('2 of 3 running')).toBeVisible();
	const own = list.getByRole('option').filter({ hasText: 'jig' });
	await expect(own.getByText('JIG', { exact: true })).toBeVisible();
	await expect(own.getByRole('button', { name: 'This is JIG’s own container: stopping or removing it would stop JIG' }).first()).toBeDisabled();
	// A page asked for; scrolled to the end, the next.
	// (The workspace's Info editor lists them too, by name, for its source.)
	const pages = () => seen.filter((s) => s.startsWith('GET containers?') && s.includes('group='));
	expect(pages()).toHaveLength(1);
	expect(pages()[0]).toContain('limit=100');
	await list.evaluate((el) => (el.scrollTop = el.scrollHeight));
	await expect.poll(() => seen.some((s) => s.startsWith('GET containers?') && s.includes('offset=100'))).toBe(true);
	// Past 150, only the rows in view and near it are drawn.
	await expect(list.getByText('svc-101')).toBeAttached();
	await list.evaluate((el) => (el.scrollTop = el.scrollHeight));
	await expect(list.getByText('svc-199')).toBeAttached();
	await expect(list.getByText('svc-005', { exact: true })).not.toBeAttached();
	expect(await list.getByRole('option').count()).toBeLessThan(120);
});

test('shows a container in the sidebar, stops it, and switches kinds in the toolbar', async ({ page }) => {
	const seen = await standIn(page);
	// What the window tells the engine it shows: the editor open, and whose stats to read.
	const told: { open: boolean; stats: string[] }[] = [];
	page.on('websocket', (ws) => ws.on('framesent', (f) => {
		const m = typeof f.payload === 'string' ? JSON.parse(f.payload) : null;
		if (m?.type === 'containers') told.push(m);
	}));
	await openContainers(page);
	const list = page.getByRole('listbox', { name: 'Containers' });
	await list.getByRole('option').filter({ hasText: 'svc-001' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar.getByRole('textbox', { name: 'Name' })).toHaveValue('svc-001');
	// The host's details are at the top of the toolbar, above the kinds (E100).
	const host = page.getByRole('complementary', { name: 'Kinds' });
	await expect(host.getByText('Docker 27.3.1')).toBeVisible();
	await expect(host.getByText('/var/run/docker.sock')).toBeVisible();
	await expect.poll(() => told.at(-1)?.stats.includes(container(1).id)).toBe(true);
	expect(told.at(-1)?.open).toBe(true);
	for (const theme of process.env.JIG_SHOTS ? ['dark', 'light'] : []) {
		await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
		await page.screenshot({ path: `${process.env.JIG_SHOTS}/containers-${theme}.png` });
	}
	await list.getByRole('option').filter({ hasText: 'svc-001' }).getByRole('button', { name: 'Stop' }).click();
	await expect.poll(() => seen.some((s) => s.startsWith(`POST containers/${container(1).id}/stop`))).toBe(true);
	// The toolbar's kinds switch the list, the one shown marked.
	const kinds = page.getByRole('listbox', { name: 'Kinds' });
	await expect(kinds.getByRole('option', { name: /^Containers/ })).toHaveAttribute('aria-selected', 'true');
	await expect(kinds.getByRole('option', { name: 'Containers 300' })).toBeVisible();
	await kinds.getByRole('option', { name: /^Images/ }).click();
	await expect(kinds.getByRole('option', { name: /^Images/ })).toHaveAttribute('aria-selected', 'true');
	await expect(sidebar.getByRole('tab', { name: 'Images' })).toHaveCount(0);
	const images = page.getByRole('listbox', { name: 'Items' });
	await expect(images.getByText('nginx:latest')).toBeVisible();
	await expect(images.getByText('(Untagged)')).toBeVisible();
	// No container's stats while the images show; closed, the editor lets the events go.
	await expect.poll(() => told.at(-1)?.stats).toEqual([]);
	await page.getByRole('button', { name: 'Editor type: Containers' }).click();
	await page.getByRole('menuitem', { name: 'Terminal', exact: true }).click();
	await expect.poll(() => told.at(-1)?.open).toBe(false);
});

test('switches kinds with an item of each selected, and Info beside it, the sidebar showing each kind’s own', async ({ page }) => {
	await standIn(page);
	await openContainers(page);
	// The workspace's Info editor is beside it.
	await expect(page.getByRole('toolbar', { name: 'Info header' })).toBeVisible();
	const kinds = page.getByRole('listbox', { name: 'Kinds' });
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await page.getByRole('listbox', { name: 'Containers' }).getByRole('option').filter({ hasText: 'svc-001' }).click();
	await expect(sidebar.getByRole('textbox', { name: 'Name' })).toHaveValue('svc-001');
	await kinds.getByRole('option', { name: /^Images/ }).click();
	await page.getByRole('listbox', { name: 'Items' }).getByRole('option').filter({ hasText: 'nginx:latest' }).click();
	await expect(sidebar.getByText('linux/amd64')).toBeVisible();
	// Each switch shows the kind's own selected item, never the other kind's as it.
	for (let i = 0; i < 3; i++) {
		await kinds.getByRole('option', { name: /^Containers/ }).click();
		await expect(sidebar.getByRole('textbox', { name: 'Name' })).toHaveValue('svc-001');
		await kinds.getByRole('option', { name: /^Images/ }).click();
		await expect(sidebar.getByText('linux/amd64')).toBeVisible();
	}
	await expect(page.getByText('Somewhere a developer is getting paged', { exact: false })).toHaveCount(0);
});

test('asks before pruning volumes, and sends it again confirmed', async ({ page }) => {
	const seen = await standIn(page);
	await openContainers(page);
	await page.keyboard.press('Escape');
	const header = page.getByRole('toolbar', { name: 'Containers header' });
	await page.getByRole('listbox', { name: 'Kinds' }).getByRole('option', { name: /^Volumes/ }).click();
	await expect(page.getByRole('listbox', { name: 'Items' }).getByText('pgdata')).toBeVisible();
	await header.getByRole('button', { name: 'Volume', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Prune Volumes…' }).click();
	const dialog = page.getByRole('alertdialog', { name: 'Prune Volumes?' }).or(page.getByRole('dialog', { name: 'Prune Volumes?' }));
	await expect(dialog).toBeVisible();
	await dialog.getByRole('button', { name: 'Prune' }).click();
	await expect.poll(() => seen.filter((s) => s.startsWith('POST volumes/prune'))).toEqual(['POST volumes/prune {"every":false}', 'POST volumes/prune {"every":false,"confirm":true}']);
});

const at = (s: number) => `2026-11-27T10:00:${String(s).padStart(2, '0')}.000000000Z`;

test('shows a container’s output in Info from its row, by stream, followed, and says when it’s gone', async ({ page }) => {
	await standIn(page);
	const id = container(1).id;
	const read: string[] = [];
	await page.route(new RegExp(`/api/containers/containers/${id}/logs`), (route) => {
		read.push(new URL(route.request().url()).search);
		return route.fulfill({ json: { id, name: 'svc-001', tty: false, running: true, truncated: false, lines: [['stdout', at(1), '\x1b[32mlistening\x1b[0m on :80\x1b]0;title\x07'], ['stderr', at(2), 'warning: no config']] } });
	});
	const { told, send } = await events(page);
	await openContainers(page);
	const list = page.getByRole('listbox', { name: 'Containers' });
	await list.getByRole('option').filter({ hasText: 'svc-001' }).getByRole('button', { name: 'Logs' }).click();

	// The workspace's Info editor shows it, its source in its header.
	const header = page.getByRole('toolbar', { name: 'Info header' });
	await expect(header.getByRole('button', { name: 'Source: svc-001' })).toBeVisible();
	const output = page.getByRole('log', { name: 'svc-001’s output' });
	// Its colours drawn, the escapes not shown; stderr marked, not drawn as an error.
	await expect(output.getByText('listening on :80', { exact: true })).toBeVisible();
	const green = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--colour-feedback-success').trim());
	expect(green).not.toBe('');
	await expect(output.locator('.cl-run', { hasText: 'listening' })).toHaveCSS('color', await page.evaluate((c) => {
		const probe = document.body.appendChild(document.createElement('div'));
		probe.style.color = c;
		const got = getComputedStyle(probe).color;
		probe.remove();
		return got;
	}, 'var(--colour-feedback-success)'));
	await expect(output.getByRole('img', { name: 'stderr' })).toHaveCount(1);
	const ink = await output.getByText('listening on :80', { exact: true }).evaluate((el) => getComputedStyle(el).color);
	await expect(output.getByText('warning: no config')).toHaveCSS('color', ink);
	await expect.poll(() => told.at(-1)?.logs).toEqual([id]);
	expect(read).toEqual(['?tail=5000']);

	// Lines as the engine streams them, those read already not shown twice.
	send({ logs: { id, lines: [['stderr', at(2), 'warning: no config'], ['stdout', at(3), 'GET / 200'], ['stderr', at(4), 'error: upstream timed out']] } });
	await expect(output.getByText('error: upstream timed out')).toBeVisible();
	await expect(output.getByText('warning: no config')).toHaveCount(1);
	// The kinds filter is the streams, with their counts.
	await header.getByRole('radio', { name: /^stderr/ }).locator('..').click();
	await expect(header.getByRole('radio', { name: 'stderr 2' })).toBeChecked();
	await expect(output.getByText('GET / 200')).toHaveCount(0);
	await expect(output.getByText('error: upstream timed out')).toBeVisible();

	if (process.env.JIG_SHOTS) {
		await header.getByRole('radio', { name: 'All' }).locator('..').click();
		const E = '\x1b';
		const said = (n: number, level: string, colour: number, text: string) =>
			['stderr', at(10 + n), `${E}[90m2026/11/27 10:00AM${E}[0m ${E}[${colour}m${level}${E}[0m ${E}[1m${text}${E}[0m ${E}[36mpid=${E}[0m${40 + n}`];
		send({ logs: { id, lines: [said(0, 'INF', 32, 'starting Portainer'), said(1, 'WRN', 33, 'encryption key file not present'), said(2, 'ERR', 31, 'upstream timed out'), said(3, 'DBG', 35, 'reading the database'), ['stdout', at(14), `${E}[38;5;208morange${E}[0m and ${E}[38;2;80;160;255mtrue colour${E}[0m, ${E}[2mdim${E}[0m, ${E}[3mitalic${E}[0m, ${E}[4munderlined${E}[0m`]] } });
		await expect(output.getByText('true colour')).toBeVisible();
		for (const theme of ['dark', 'light']) {
			await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
			await output.screenshot({ path: `${process.env.JIG_SHOTS}/container-output-${theme}.png` });
		}
	}
	send({ logs: { id, state: 'gone' } });
	await expect(output.getByText('svc-001 was removed. What it wrote until then is kept here.')).toBeVisible();

	// Back to JIG's log, and the engine stops following it.
	await header.getByRole('button', { name: 'Source: svc-001' }).click();
	await page.getByRole('menuitem', { name: 'JIG', exact: true }).click();
	await expect(header.getByRole('radio', { name: /^Errors/ }).locator('..')).toBeVisible();
	await expect.poll(() => told.at(-1)?.logs).toEqual([]);
});

test('a container writing a lot keeps about 512 KB and draws only the lines in view', async ({ page }) => {
	await standIn(page);
	const id = container(1).id;
	await page.route(new RegExp(`/api/containers/containers/${id}/logs`), (route) =>
		route.fulfill({ json: { id, name: 'svc-001', tty: false, running: true, truncated: false, lines: [] } })
	);
	const { send } = await events(page);
	await openContainers(page);
	await page.getByRole('listbox', { name: 'Containers' }).getByRole('option').filter({ hasText: 'svc-001' }).getByRole('button', { name: 'Logs' }).click();
	const output = page.getByRole('log', { name: 'svc-001’s output' });
	await expect(output.getByText('svc-001 hasn’t written anything yet.')).toBeVisible();

	// 100,000 lines of about 90 characters, in batches as the engine sends them.
	const started = Date.now();
	for (let b = 0; b < 100; b++) {
		const lines = Array.from({ length: 1000 }, (_, i) => {
			const n = b * 1000 + i;
			return [n % 10 ? 'stdout' : 'stderr', `2026-11-27T10:${String(Math.floor(n / 6000)).padStart(2, '0')}:${String(Math.floor(n / 100) % 60).padStart(2, '0')}.${String(n).padStart(9, '0')}Z`, `line ${String(n).padStart(6, '0')} ${'x'.repeat(80)}`];
		});
		send({ logs: { id, lines } });
	}
	await expect(output.getByText(/^line 099999/)).toBeInViewport();
	const took = Date.now() - started;
	expect(await output.locator('.cl-row').count()).toBeLessThan(150);
	// 512 KB of lines of about 130 bytes kept: the oldest is about 4,000 from the end.
	await output.evaluate((el) => (el.scrollTop = 0));
	await expect(output.getByText('Only the last 512 KB or so is kept: older lines were let go.')).toBeVisible();
	const first = Number((await output.locator('.cl-row').first().innerText()).match(/line (\d+)/)![1]);
	const kept = 100_000 - first;
	expect(kept).toBeGreaterThan(3000);
	expect(kept).toBeLessThan(4500);
	console.log(`100,000 lines followed in ${took} ms, ${kept} kept`);
});
