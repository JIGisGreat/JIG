/* The README's credits, made from About JIG's (`src/lib/app/acknowledgements.ts`), so the two are
   one list: `npm run credits` writes it between the README's credits markers, and `npm run check`
   says when it's out of date (`creditsProblems`). `npm run credits -- --print` prints the list
   alone, as Markdown, for JIG's website to take. */

import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { ACKNOWLEDGEMENTS, GROUP_TITLES } from '../src/lib/app/acknowledgements.ts';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const README = 'README.md';
const START = '<!-- credits: made from src/lib/app/acknowledgements.ts by `npm run credits` -->';
const END = '<!-- /credits -->';

/** A table cell's text, its pipes escaped. */
const cell = (s) => s.replace(/\|/g, '\\|');

const table = (entries) => ['| Project | Licence |', '|---|---|', ...entries.map((e) => `| [${cell(e.name)}](${e.url}) | ${cell(e.licence)} |`)];

/** The list as Markdown: a heading and a table for each group, what its entries use folded under. */
export function creditsMarkdown() {
	const out = [];
	for (const group of ACKNOWLEDGEMENTS) {
		const titles = GROUP_TITLES[group.id];
		out.push(`### ${titles.title}`, '', ...table(group.entries), '');
		if (group.uses)
			out.push('<details>', `<summary>${titles.uses} (${group.uses.length})</summary>`, '', ...table(group.uses), '', '</details>', '');
	}
	out.push('Product names are trademarks of their owners; JIG isn’t affiliated with or endorsed by them.');
	return out.join('\n');
}

const readme = () => readFileSync(`${ROOT}/${README}`, 'utf8');

/** The README with its credits made again, or null when it has no markers. */
function remade(src) {
	const a = src.indexOf(START);
	const b = src.indexOf(END);
	if (a < 0 || b < a) return null;
	return `${src.slice(0, a)}${START}\n\n${creditsMarkdown()}\n\n${src.slice(b)}`;
}

/** What's wrong with the README's credits: out of date with acknowledgements.ts. */
export function creditsProblems() {
	const src = readme().replace(/\r\n/g, '\n');
	const made = remade(src);
	if (made === null) return [`${README}  credits: its credits markers are missing.`];
	return made === src ? [] : [`${README}  credits: out of date with src/lib/app/acknowledgements.ts; run \`npm run credits\`.`];
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
	if (process.argv.includes('--print')) console.log(creditsMarkdown());
	else {
		const made = remade(readme());
		if (made === null) throw new Error(`${README} has no credits markers`);
		writeFileSync(`${ROOT}/${README}`, made);
		console.log(`${README}: credits made`);
	}
}
