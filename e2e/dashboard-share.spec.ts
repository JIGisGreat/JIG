/* Sharing an app (docs/editors/dashboard/apps.md#sharing-an-app): a dashboard whose form runs when
   shown and whose Finished runs another is exported, deleted and imported back; the Import dialog
   lists what its wires run, and it arrives with its wires, running only when asked. */

import type { APIRequestContext } from '@playwright/test';
import { expect, menu, openLayout, test } from './fixtures.ts';

/** A copy of Text Basics under its own id and name. */
async function workflow(request: APIRequestContext, id: string, name: string) {
	const wf = await (await request.get('/api/workflows/default-text-basics')).json();
	expect((await request.put(`/api/workflows/${id}`, { data: { ...wf, id, name } })).ok()).toBe(true);
}

test('an app is shared with what its wires run, listed at import', async ({ page, request }) => {
	await workflow(request, 'fetch', 'Fetch');
	await workflow(request, 'save', 'Save');
	const made = await request.post('/api/dashboards', {
		data: {
			name: 'App',
			placements: [
				{ id: 'a', source: 'lib:fetch:root', title: 'Start', update: 'load', actions: [{ event: 'finished', placement: 'b', do: 'run' }] },
				{ id: 'b', source: 'lib:save:root', title: 'Then', x: 6 }
			]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const { id, key } = (await made.json()) as { id: string; key: string };
	expect((await request.post('/api/export', { data: { items: [key], path: 'App.jig' } })).ok()).toBe(true);
	for (const path of [`/api/dashboards/${id}`, '/api/workflows/fetch', '/api/workflows/save']) {
		expect((await request.delete(path)).ok()).toBe(true);
	}

	await openLayout(page);
	await menu(page, 'File', 'Import…');
	await page.getByRole('dialog', { name: 'Import' }).getByText('App.jig', { exact: true }).dblclick();
	const inspect = page.getByRole('dialog', { name: 'Import “App.jig”' });
	await expect(inspect).toContainText('“Start” runs “Fetch” when shown: only when asked from now on');
	await expect(inspect).toContainText('“Then” runs “Save” after “Start”: only when asked from now on');
	await inspect.getByRole('button', { name: 'Import', exact: true }).click();

	await expect.poll(async () => (await request.get(`/api/dashboards/${id}`)).status()).toBe(200);
	const got = (await (await request.get(`/api/dashboards/${id}`)).json()) as { placements: { id: string; update: string; actions?: unknown[] }[] };
	const start = got.placements.find((p) => p.id === 'a')!;
	expect(start.update).toBe('manual');
	expect(start.actions).toEqual([{ event: 'finished', placement: 'b', do: 'run' }]);
	expect((await request.get('/api/workflows/save')).status()).toBe(200);
});
