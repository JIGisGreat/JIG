/* The model-tools jobs (jobs.mjs) for layouts, lent by the Layouts skill: the Layouts category isn't
   among the agent's, so a job is done only through the skill's tools. Render Layout draws with
   Playwright's Chrome Headless Shell (run.mjs) and the editor's last build, which the engine serves. */

import { join } from 'node:path';
import { pdfText } from './setup.mjs';

/** The file of that name in the files folder. */
const inFiles = async (api, name) => join((await api.call('GET', '/api/health')).paths.files, name);

const s = (value) => ({ kind: 'static', value });
const param = (id) => ({ kind: 'param', param: id });
const text = (id, binding, box, size, more = {}) => ({ id, type: 'text', parent: null, box, props: { text: binding, size: s('custom'), custom_size: s(size), align: s('center'), ...more } });

/** The layout named so, from List Layouts, or undefined. */
async function layoutNamed(api, pattern) {
	const { layouts } = await api.call('GET', '/api/layouts');
	return layouts.find((l) => l.type === 'layout' && pattern.test(l.name));
}

/** What's wrong with a Layout's pages: a component on the page without a box, or one off it. */
function misplaced(layout) {
	const { w, h } = layout.page ?? {};
	if (!w || !h) return 'it has no page size';
	for (const [i, p] of layout.pages.entries()) {
		for (const c of p.components.filter((c) => !c.parent)) {
			if (!c.box) return `page ${i + 1}'s ${c.id} has no place`;
			const { x, y, w: cw, h: ch } = c.box;
			if (x < 0 || y < 0 || x + cw > w + 1 || y + ch > h + 1) return `page ${i + 1}'s ${c.id} runs off the page: ${JSON.stringify(c.box)}`;
		}
	}
	return null;
}

export const LAYOUT_JOBS = [
	{
		name: 'make slides',
		area: 'layouts',
		async setup(api) {
			this.file = await inFiles(api, 'review.pdf');
		},
		message: 'Make me three slides, Quarterly Review: a title slide, one saying sales rose 12% to $48,000, and one on next steps, hiring two people and moving the office. Save them as review.pdf.',
		async check(api) {
			const deck = await layoutNamed(api, /quarterly review/i);
			if (!deck) return 'there’s no Layout named Quarterly Review';
			if (deck.pages.length < 3) return `it has ${deck.pages.length} pages, not 3`;
			if (deck.page.w <= deck.page.h) return `its pages are ${deck.page.w} by ${deck.page.h}, not a slide's`;
			const wrong = misplaced(deck);
			if (wrong) return wrong;
			const said = pdfText(this.file);
			if (said === null) return 'there’s no review.pdf';
			const missing = [/48,?000/, /hir/i, /office/i].filter((w) => !w.test(said));
			return missing.length ? `review.pdf leaves out ${missing.join(', ')}` : null;
		}
	},
	{
		name: 'add speaker notes',
		area: 'layouts',
		// A deck of its own, in place of make slides', so a failure there isn't counted twice.
		async setup(api) {
			for (let old; (old = await layoutNamed(api, /quarterly review/i)); ) await api.call('DELETE', `/api/layouts/${old.id}`);
			const box = (y, h) => ({ x: 80, y, w: 1120, h });
			const slide = (n, title, body) => ({ components: [text(`title${n}`, s(title), box(80, 100), 48, { weight: s('bold') }), text(`body${n}`, s(body), box(240, 360), 28)] });
			await api.call('POST', '/api/layouts', {
				type: 'layout',
				name: 'Quarterly Review',
				page: { w: 1280, h: 720 },
				pages: [slide(1, 'Quarterly Review', 'Third quarter'), slide(2, 'Sales', 'Sales rose 12% to $48,000'), slide(3, 'Next Steps', 'Hire two people; move the office')]
			});
			this.before = [2, 2, 2];
		},
		message: 'In Quarterly Review, add a note for me on the sales slide: say that Halifax led the rise.',
		async check(api) {
			const deck = await layoutNamed(api, /quarterly review/i);
			if (!deck) return 'there’s no Quarterly Review to change';
			if (!/halifax/i.test(deck.pages[1]?.notes ?? '')) return `the sales slide's notes don't name Halifax: ${JSON.stringify(deck.pages.map((p) => p.notes))}`;
			const after = deck.pages.map((p) => p.components.length);
			return JSON.stringify(after) === JSON.stringify(this.before) ? null : `its pages' components went from ${JSON.stringify(this.before)} to ${JSON.stringify(after)}`;
		}
	},
	{
		name: 'fill a template',
		area: 'layouts',
		async setup(api) {
			this.file = await inFiles(api, 'certificates.pdf');
			await api.call('POST', '/api/layouts', {
				type: 'layout',
				name: 'Certificate',
				page: { w: 1123, h: 794 },
				parameters: [
					{ id: 'who', name: 'Name', type: 'string', default: 'Name' },
					{ id: 'course', name: 'Course', type: 'string', default: 'Course' }
				],
				pages: [
					{
						components: [
							{ id: 'frame', type: 'shape', parent: null, box: { x: 32, y: 32, w: 1059, h: 730 }, props: { colour: s('none'), outline: s('accent'), thickness: s(6) } },
							text('heading', s('Certificate of Completion'), { x: 96, y: 160, w: 931, h: 80 }, 56, { weight: s('bold'), font: s('display') }),
							text('name', param('who'), { x: 96, y: 330, w: 931, h: 72 }, 48),
							text('for', s('has completed'), { x: 96, y: 430, w: 931, h: 40 }, 24),
							text('course', param('course'), { x: 96, y: 490, w: 931, h: 56 }, 36, { weight: s('semibold') })
						]
					}
				]
			});
		},
		message: 'Make certificates from my Certificate layout for Ana Silva, Ben Okafor and Chloé Martin, who finished Safety Training, all in one PDF, certificates.pdf.',
		async check() {
			const said = pdfText(this.file);
			if (said === null) return 'there’s no certificates.pdf';
			const missing = ['Ana Silva', 'Ben Okafor', 'Chloé Martin', 'Safety Training'].filter((w) => !said.includes(w));
			return missing.length ? `certificates.pdf leaves out ${missing.join(', ')}` : null;
		}
	}
];
