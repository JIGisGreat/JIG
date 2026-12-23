/* Markdown's `chart` fences (./markdown-charts.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Marked } from 'marked';
import { markdownParts } from './markdown-charts.ts';

const md = new Marked({ gfm: true });
const BAR = '{"xAxis": {"type": "category"}, "series": [{"type": "bar", "data": [1, 2]}]}';

test('a chart fence is drawn between the text before and after it', () => {
	const parts = markdownParts(md, `Sales:\n\n\`\`\`chart\n${BAR}\n\`\`\`\n\nUp **a lot**.`);
	assert.equal(parts.length, 3);
	assert.match((parts[0] as { html: string }).html, /<p>Sales:<\/p>/);
	assert.deepEqual((parts[1] as { chart: unknown }).chart, JSON.parse(BAR));
	assert.match((parts[2] as { html: string }).html, /<strong>a lot<\/strong>/);
});

test('text without a chart is one part, as it was', () => {
	const source = '# Title\n\n```js\nlet a = 1;\n```\n';
	assert.deepEqual(markdownParts(md, source), [{ html: md.parse(source) as string }]);
});

test('a fence that isn’t an object yet, or isn’t at the top level, is code', () => {
	for (const source of ['```chart\n{"series": [\n```', '```chart\n[1, 2]\n```', '```chart\n{"series": []', `- one\n\n  \`\`\`chart\n  ${BAR}\n  \`\`\``]) {
		const parts = markdownParts(md, source);
		assert.equal(parts.length, 1, source);
		assert.match((parts[0] as { html: string }).html, /<code/, source);
	}
});

test('a chart already drawn is the same object as the text grows', () => {
	const kept = new Map<string, Record<string, unknown>>();
	const first = markdownParts(md, `\`\`\`chart\n${BAR}\n\`\`\`\n\nMore`, kept)[0] as { chart: unknown };
	const again = markdownParts(md, `\`\`\`chart\n${BAR}\n\`\`\`\n\nMore text`, kept)[0] as { chart: unknown };
	assert.equal(again.chart, first.chart);
	assert.equal(kept.size, 1);
});

test('reference links reach every part', () => {
	const parts = markdownParts(md, `[JIG][j]\n\n\`\`\`chart\n${BAR}\n\`\`\`\n\n[again][j]\n\n[j]: https://example.com`);
	assert.match((parts[0] as { html: string }).html, /href="https:\/\/example.com"/);
	assert.match((parts[2] as { html: string }).html, /href="https:\/\/example.com"/);
});
