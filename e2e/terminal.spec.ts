/* The Terminal (docs/editors/terminal.md): opening one starts no session; one is started when
   it's asked for. The sessions are stood in in the page, counting the shells asked for: what the
   engine does with them is its tests' (engine/tests/test_process.py). A program's link asks in
   JIG's own dialog (Q-30e). */

import { expect, openLayout, test } from './fixtures.ts';

test('a Terminal starts no shell on opening, only when New Terminal is asked for (E100)', async ({ page }) => {
	let posted = 0;
	const session = {
		id: 'term-1', name: 'Terminal', kind: 'terminal', folder: '/files', cwd: '/files', shell: 'bash', pid: 1, running: true,
		exit_code: null, created: '2026-11-30T10:00:00-05:00'
	};
	await page.route(/\/api\/terminals$/, (route) => {
		if (route.request().method() === 'POST') {
			posted++;
			return route.fulfill({ json: session });
		}
		return route.fulfill({ json: { terminals: posted ? [session] : [], available: true, why: null, why_said: null, files: '/files' } });
	});
	await page.routeWebSocket(/\/api\/terminals\/term-1$/, (ws) => {
		ws.send(JSON.stringify({ type: 'hello', ...session }));
		ws.send(Buffer.from('\x1b[1;32mtim@jig\x1b[0m:\x1b[1;34m~/files\x1b[0m $ '));
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Terminal', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Terminal header' }).first();
	await expect(header).toBeVisible();

	// Nothing is running: the body offers New Terminal, and no shell was asked for.
	await expect(page.getByText('No terminal open.')).toBeVisible();
	await page.waitForLoadState('networkidle');
	expect(posted).toBe(0);

	await page.getByRole('button', { name: 'New Terminal' }).click();
	await expect.poll(() => posted).toBe(1);
	await expect(header.getByRole('textbox', { name: 'Terminal name' })).toHaveValue('Terminal');
});

test('the backlog replayed on connecting answers none of its queries; live output does (QA-22)', async ({ page }) => {
	const session = {
		id: 'term-2', name: 'Terminal', kind: 'terminal', folder: '/files', cwd: '/files', shell: 'bash', pid: 1, running: true,
		exit_code: null, created: '2026-11-30T10:00:00-05:00'
	};
	let posted = 0;
	await page.route(/\/api\/terminals$/, (route) => {
		if (route.request().method() === 'POST') {
			posted++;
			return route.fulfill({ json: session });
		}
		return route.fulfill({ json: { terminals: posted ? [session] : [], available: true, why: null, why_said: null, files: '/files' } });
	});
	const inputs: string[] = [];
	let live: ((text: string) => void) | null = null;
	await page.routeWebSocket(/\/api\/terminals\/term-2$/, (ws) => {
		ws.onMessage((m) => {
			const message = JSON.parse(String(m));
			if (message.type === 'input' || message.type === 'binary') inputs.push(message.data);
		});
		ws.send(JSON.stringify({ type: 'hello', ...session }));
		// A cursor position query and a colour query, as `cat` of a file once wrote them.
		ws.send(Buffer.from('old output\x1b[6n\x1b]10;?\x07\r\n$ '));
		ws.send(JSON.stringify({ type: 'replayed' }));
		live = (text) => ws.send(Buffer.from(text));
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Terminal', exact: true }).click();
	await page.getByRole('button', { name: 'New Terminal' }).click();
	await expect(page.locator('.xterm-rows')).toContainText('old output');
	// What an answer would have sent has had time to reach the socket.
	await page.waitForTimeout(300);
	expect(inputs).toEqual([]);

	// A program asking now is answered, as a terminal answers.
	live!('\x1b[6n');
	await expect.poll(() => inputs.some((i) => /\x1b\[\d+;\d+R/.test(i))).toBe(true);
});

test('a program’s link asks in JIG’s own dialog, never the browser’s (Q-30e)', async ({ page }) => {
	const session = {
		id: 'term-3', name: 'Terminal', kind: 'terminal', folder: '/files', cwd: '/files', shell: 'bash', pid: 1, running: true,
		exit_code: null, created: '2026-11-30T10:00:00-05:00'
	};
	await page.route(/\/api\/terminals$/, (route) =>
		route.fulfill({ json: { terminals: [session], available: true, why: null, why_said: null, files: '/files' } })
	);
	await page.routeWebSocket(/\/api\/terminals\/term-3$/, (ws) => {
		ws.send(JSON.stringify({ type: 'hello', ...session }));
		ws.send(Buffer.from('\x1b]8;;https://example.com/page\x1b\\Example\x1b]8;;\x1b\\ '));
	});
	const asked: string[] = [];
	page.on('dialog', (d) => {
		asked.push(d.message());
		void d.dismiss();
	});
	let opened = 0;
	await page.context().route('https://example.com/**', (route) => {
		opened++;
		return route.fulfill({ body: 'ok' });
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Terminal', exact: true }).click();
	const link = page.locator('.xterm-rows span', { hasText: 'Example' }).first();
	await expect(link).toBeVisible();
	// The rows lie under xterm's own layers, so the pointer goes to where the link is drawn.
	const at = (await link.boundingBox())!;
	await page.mouse.move(at.x + at.width / 2, at.y + at.height / 2);
	await page.mouse.move(at.x + at.width / 2 + 1, at.y + at.height / 2);
	await page.mouse.down();
	await page.mouse.up();
	const dialog = page.getByRole('dialog', { name: 'Open Link?' });
	await expect(dialog).toContainText('https://example.com/page');
	expect(asked).toEqual([]);
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	await expect(dialog).toBeHidden();
	expect(opened).toBe(0);
});
