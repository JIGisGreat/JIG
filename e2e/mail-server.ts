/* The mail tests' servers and account (mail.spec.ts, contact-editor.spec.ts): `engine/tests/serve_mail.py`,
   the engine tests' IMAP and SMTP servers, started for each test. */

import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process';
import { createInterface } from 'node:readline';
import type { APIRequestContext } from '@playwright/test';
import { expect } from './fixtures.ts';

/** The IMAP server with an Inbox of `count`, and its address once it's ready; with `anaOnce`,
    Ana sends only the oldest. */
export async function mailServer(count: number, anaOnce = false): Promise<{ url: string; smtp: string; stop: () => void }> {
	const args = ['run', '--project', 'engine', 'python', '-I', 'engine/tests/serve_mail.py', String(count), ...(anaOnce ? ['--ana-once'] : [])];
	const child: ChildProcessWithoutNullStreams = spawn('uv', args);
	child.stderr.on('data', (d) => process.stderr.write(d));
	const line = await new Promise<string>((resolve, reject) => {
		createInterface({ input: child.stdout }).once('line', resolve);
		child.once('exit', (code) => reject(new Error(`the mail server stopped (${code})`)));
	});
	const { url, smtp } = JSON.parse(line);
	return { url, smtp, stop: () => child.stdin.end() };
}

/** The account Work, used for mail on the server, synced. */
export async function account(request: APIRequestContext, url: string, smtp = 'smtp://127.0.0.1:1') {
	await request.put('/api/environment/WORK_PASSWORD', { data: { value: 'pw', secret: true } });
	// Made without its address, so nothing looks for its servers on the internet.
	await request.post('/api/accounts', { data: { kind: 'standard', email: '', name: 'Work' } });
	const changed = await request.patch('/api/accounts/work', { data: { email: 'me@example.com', uses: ['mail'], imap: url, smtp } });
	expect(changed.ok(), await changed.text()).toBe(true);
	expect((await request.post('/api/mail-folders/sync', { data: {} })).ok()).toBe(true);
}
