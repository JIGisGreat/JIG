/* `npm run perf -- wires`: a dashboard of 100 placements wired in a chain (F21d,
   docs/editors/dashboard/wiring.md#wires). Each is the Relay widget: a parameter it shows and gives
   on as an output, and a text field it gives as another. The first's text field feeds the second's
   parameter and each one's parameter the next's, so typing in the first reaches all 99. Made
   through `/api/layouts` and `/api/dashboards` from the page. */

import { act } from './timing.mjs';
import { browse, switchArea } from './app.mjs';

const N = 100;

const relay = {
	name: 'Relay',
	parameters: [{ id: 'city', type: 'string' }],
	components: [
		{ id: 'shown', type: 'text', props: { text: { kind: 'param', param: 'city' } } },
		{ id: 'tf', type: 'textfield', props: { label: { kind: 'static', value: 'Type' } } }
	],
	outputs: [
		{ id: 'typed', type: 'string', value: { kind: 'control', component: 'tf' } },
		{ id: 'echo', type: 'string', value: { kind: 'param', param: 'city' } }
	]
};

async function seed(page) {
	await page.evaluate(
		async ({ relay, n }) => {
			const post = async (path, body) => {
				const r = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
				if (!r.ok) throw new Error(`POST ${path}: ${r.status} ${await r.text()}`);
				return r.json();
			};
			const w = await post('/api/layouts', relay);
			const wire = (i) => ({ city: { kind: 'placement', placement: `p${i - 1}`, output: i === 1 ? 'typed' : 'echo' } });
			const placements = Array.from({ length: n }, (_, i) => ({ id: `p${i}`, source: w.key, x: (i % 4) * 3, y: Math.floor(i / 4) * 2, w: 3, h: 2, ...(i ? { bindings: wire(i) } : {}) }));
			await post('/api/dashboards', { name: 'Wired', placements });
		},
		{ relay, n: N }
	);
}

export async function wires({ page }) {
	await seed(page);
	await act(page, 'switch area to Dashboard', () => switchArea(page, 'Node Editor', 'Dashboard'));
	const items = page.locator('.dg-item');
	await act(page, `open Wired (${N} wired placements)`, async () => {
		await browse(page, 'Browse dashboards', /Wired/);
		await items.nth(N - 1).waitFor();
	});
	const field = items.first().getByRole('textbox', { name: 'Type' });
	await field.click();
	const last = items.nth(N - 1);
	await act(page, `type in the first (10 keys, until the last of ${N} shows it)`, async () => {
		await field.pressSequentially('wired city');
		await last.getByText('wired city').waitFor();
	});
	await act(page, 'clear it (until the last shows nothing)', async () => {
		await field.fill('');
		await last.getByText('wired city').waitFor({ state: 'detached' });
	});
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Dashboard', 'Node Editor'));
}
