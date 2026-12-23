/* Undo's wait for the engine writes under way (docs/editors/window/saving-and-undo.md#undo),
   however they're sent (B65, B72), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { followFetch, writesLanded } from './writes-under-way.ts';

const later = (ms: number) => new Promise<void>((done) => setTimeout(done, ms));

/** A `fetch` whose answers come after `ms`, its body a little after that. */
function slowEngine(ms: number) {
	const scope = {
		fetch: (async () => {
			await later(ms);
			const body = new ReadableStream({
				async start(c) {
					await later(10);
					c.enqueue(new TextEncoder().encode('{"ok":true}'));
					c.close();
				}
			});
			return new Response(body, { headers: { 'content-type': 'application/json' } });
		}) as typeof fetch
	};
	followFetch(scope);
	return scope;
}

test("a write sent with a plain fetch is waited for, until its caller's step is in", async () => {
	const engine = slowEngine(30);
	const steps: string[] = [];
	void engine.fetch('/api/automations/a/projects', { method: 'POST' }).then(async (res) => {
		await res.json();
		steps.push('Add to');
	});
	await writesLanded();
	assert.deepEqual(steps, ['Add to']);
});

test('a write its caller starts once the first answers is waited for too', async () => {
	const engine = slowEngine(20);
	const steps: string[] = [];
	void engine.fetch('/api/workflows/w', { method: 'PUT' }).then(async (res) => {
		await res.json();
		await (await engine.fetch(new Request('http://localhost/api/groups', { method: 'POST' }))).json();
		steps.push('Move to New Workflow');
	});
	await writesLanded();
	assert.deepEqual(steps, ['Move to New Workflow']);
});

test("reads and other sites' requests aren't waited for, and a slow write only so long", async () => {
	const engine = slowEngine(200);
	void engine.fetch('/api/tasks');
	void engine.fetch('https://example.com/api/tasks', { method: 'POST' });
	let at = Date.now();
	await writesLanded();
	assert.ok(Date.now() - at < 50);
	void engine.fetch('/api/mail/send', { method: 'POST' });
	at = Date.now();
	await writesLanded(40);
	assert.ok(Date.now() - at < 150);
	await writesLanded();
});
