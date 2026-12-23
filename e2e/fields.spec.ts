/* Fields in the node editor (docs/graph/fields.md#socket-shapes): a field's sockets drawn as
   diamonds, one that could take a field with a dot, and a field linked where one value goes drawn
   red. */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, overCanvas, test } from './fixtures.ts';

const handle = (page: Page, node: string, id: string) =>
	page.locator(`.svelte-flow__node[data-id="${node}"] .svelte-flow__handle[data-handleid="${id}"]`);

/** Text Basics with Position scaled by a Vector Math into Transform Geometry's Translation, which
    takes one value, and a Math given nothing. */
async function withField(request: APIRequestContext): Promise<void> {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const root = doc.groups[doc.root];
	root.nodes.push(
		{ id: 'pos', type: 'geometry.position', position: [-650, 450] },
		{ id: 'scale', type: 'math.vector_math', position: [-400, 450], values: { operation: 'scale' } },
		{ id: 'move', type: 'geometry.transform', position: [-100, 450] },
		{ id: 'lone', type: 'math.math', position: [-400, 750] }
	);
	root.links.push(
		{ id: 'f1', from: ['pos', 'position'], to: ['scale', 'a'] },
		{ id: 'f2', from: ['scale', 'vector'], to: ['move', 'translation'] }
	);
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
}

test('a field’s sockets are diamonds, and one linked where one value goes is red', async ({ page, request }) => {
	await withField(request);
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('Home');
	await expect(handle(page, 'pos', 'out:position')).toHaveClass(/gn-socket--field/);
	await expect(handle(page, 'scale', 'in:a')).toHaveClass(/gn-socket--field/);
	await expect(handle(page, 'scale', 'out:vector')).toHaveClass(/gn-socket--field/);
	await expect(handle(page, 'move', 'in:translation')).toHaveClass(/gn-socket--field/);
	await expect(page.locator('.svelte-flow__edge-path.se--invalid')).toHaveCount(1);
	// A Math given nothing could take a field, and give one: a dot in each diamond.
	await expect(handle(page, 'lone', 'in:a')).toHaveClass(/gn-socket--either/);
	await expect(handle(page, 'lone', 'out:result')).toHaveClass(/gn-socket--either/);
	await expect(handle(page, 'move', 'in:rotation')).not.toHaveClass(/gn-socket--/);
});
