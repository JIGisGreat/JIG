/* A published page's background effects script
   (docs/library/sites/publishing.md#background-effects): the canvas effects' modules,
   `src/lib/components/effects/`, the same ones the window draws them with, built by Vite into one
   small script, `engine/jig/sites/effects.js`, which a site copies into its `assets/` and links
   from the pages that have one. `npm run site-effects` remakes it; its first line names a hash of
   the modules it was built from, so `npm run check` says when it's out of date
   (`siteEffectsProblems`). */

import { createHash } from 'node:crypto';
import { globSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const FROM = 'src/lib/components/effects';
const OUT = 'engine/jig/sites/effects.js';

/** A hash of the modules it's built from, in order. */
function sourcesHash() {
	const hash = createHash('sha256');
	for (const file of globSync(`${FROM}/*.ts`, { cwd: ROOT }).filter((f) => !f.endsWith('.test.ts')).sort()) {
		hash.update(file);
		hash.update(readFileSync(`${ROOT}/${file}`, 'utf8').replace(/\r\n/g, '\n'));
	}
	return hash.digest('hex').slice(0, 16);
}

const banner = (hash) => `/* JIG's background effects for a published page, built from ${FROM} (${hash}) by npm run site-effects. */`;

/** What's wrong with the built script: out of date with its modules. */
export function siteEffectsProblems() {
	let first = '';
	try {
		first = readFileSync(`${ROOT}/${OUT}`, 'utf8').split('\n', 1)[0];
	} catch {
		return [`${OUT}  site-effects: missing; run \`npm run site-effects\`.`];
	}
	return first === banner(sourcesHash()) ? [] : [`${OUT}  site-effects: out of date with ${FROM}; run \`npm run site-effects\`.`];
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
	const { build } = await import('vite');
	const out = await build({
		configFile: false,
		root: ROOT,
		logLevel: 'warn',
		build: {
			write: false,
			minify: true,
			target: 'es2020',
			lib: { entry: `${ROOT}/${FROM}/site.ts`, formats: ['iife'], name: 'jigEffects', fileName: () => 'effects.js' }
		}
	});
	const chunk = [out].flat().flatMap((o) => o.output).find((o) => o.type === 'chunk');
	if (!chunk) throw new Error('Vite built nothing');
	writeFileSync(`${ROOT}/${OUT}`, `${banner(sourcesHash())}\n${chunk.code.trim()}\n`);
	console.log(`${OUT}: ${Buffer.byteLength(chunk.code)} bytes`);
}
