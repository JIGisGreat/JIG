/* `npm run perf -- agents`: 200 agents (QA-158), made through `/api/agents`: their list's size,
   and switching an area to the Agents editor. */

import { engineCall as call } from '../scratch-env.mjs';
import { act } from './timing.mjs';
import { switchArea } from './app.mjs';

/** 200 agents, each with a greeting. */
export async function agentsSeed(engine) {
	for (let i = 0; i < 200; i++) await call(engine, 'POST', '/api/agents', { name: `Agent ${i}`, greeting: `Hello, I'm agent ${i}.` });
	return '200 agents';
}

export async function agents({ page }) {
	const size = await page.evaluate(async () => (await (await fetch('/api/agents')).text()).length);
	console.log(`  GET /api/agents: ${(size / 1024).toFixed(0)} KB`);
	await act(page, 'switch area to Agents (200 agents)', () => switchArea(page, 'Node Editor', 'Agents'));
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Agents', 'Node Editor'));
}
