/* The icon picker's tabs (src/lib/components/IconPicker.svelte): Lucide's categories, which its
   site gives per icon and the installed set (@iconify-json/lucide) doesn't carry. Kept in the
   repository so the picker needs no network. Run it again after updating the set, with
   `node scripts/icon-categories.mjs`, or `node scripts/icon-categories.mjs saved.json` given a
   copy of SOURCE saved by hand. Only icons the installed set has are kept, each under every
   category Lucide lists it in. */

import { readFileSync, writeFileSync } from 'node:fs';

const SOURCE = 'https://lucide.dev/api/categories';
const OUT = 'src/lib/components/icon-categories.json';

const installed = new Set(Object.keys(JSON.parse(readFileSync('node_modules/@iconify-json/lucide/icons.json', 'utf8')).icons));

/** @type {Record<string, string[]>} icon → its categories */
const byIcon = process.argv[2] ? JSON.parse(readFileSync(process.argv[2], 'utf8')) : await download();

async function download() {
	const res = await fetch(SOURCE);
	if (!res.ok) throw new Error(`${SOURCE}: ${res.status}`);
	return res.json();
}

/** @type {Record<string, string[]>} */
const byCategory = {};
for (const [icon, categories] of Object.entries(byIcon)) {
	if (!installed.has(icon)) continue;
	for (const c of categories) (byCategory[c] ??= []).push(icon);
}

const sorted = Object.fromEntries(Object.keys(byCategory).sort().map((c) => [c, byCategory[c].sort()]));
writeFileSync(OUT, JSON.stringify(sorted) + '\n');
console.log(`${OUT}: ${Object.keys(sorted).length} categories, ${new Set(Object.values(sorted).flat()).size} of ${installed.size} icons`);
