/* `t()`'s lookups and values (docs/architecture/i18n/keys.md#keys), run by `npm run
 * test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { catalogueKey, fill, lookUp, matchLanguage, pseudo, split, unwrapped, type Catalogue } from './translate.ts';

const fr: Catalogue = {
	Send: 'Envoyer',
	Open: 'Ouvrir',
	'state\u0004Open': 'Ouvert',
	'{n} tool': { one: '{n} outil', other: '{n} outils' },
	'Deleted {name}': '{name} supprimé'
};

// Polish has four plural forms: 1, 2–4, 5–21 and fractions.
const pl: Catalogue = { '{n} file': { one: '{n} plik', few: '{n} pliki', many: '{n} plików', other: '{n} pliku' } };

test('a key reads as its translation, or as the English without one', () => {
	assert.equal(lookUp(fr, 'fr-CA', 'Send', null), 'Envoyer');
	assert.equal(lookUp(fr, 'fr-CA', 'Cancel', null), 'Cancel');
	assert.equal(lookUp(null, 'en-CA', 'Send', null), 'Send');
});

test('a context tells one English word from another', () => {
	assert.equal(catalogueKey('Open', 'state'), 'state\u0004Open');
	assert.equal(lookUp(fr, 'fr-CA', 'Open', null), 'Ouvrir');
	assert.equal(lookUp(fr, 'fr-CA', 'Open', null, 'state'), 'Ouvert');
	assert.equal(lookUp(fr, 'fr-CA', 'Close', null, 'state'), 'Close');
});

test("a plural form is picked by the language's rules", () => {
	const tools = ['{n} tool', '{n} tools'] as const;
	assert.equal(lookUp(null, 'en-CA', tools, { n: 1 }), '{n} tool');
	assert.equal(lookUp(null, 'en-CA', tools, { n: 0 }), '{n} tools');
	assert.equal(lookUp(fr, 'fr-CA', tools, { n: 0 }), '{n} outil');
	assert.equal(lookUp(fr, 'fr-CA', tools, { n: 2 }), '{n} outils');
	const files = ['{n} file', '{n} files'] as const;
	assert.deepEqual(
		[1, 3, 5, 22, 1.5].map((n) => lookUp(pl, 'pl', files, { n })),
		['{n} plik', '{n} pliki', '{n} plików', '{n} pliki', '{n} pliku']
	);
	// A form the catalogue lacks falls back to its other, then to the English.
	assert.equal(lookUp({ '{n} file': { other: 'x' } }, 'pl', files, { n: 1 }), 'x');
	assert.equal(lookUp({ '{n} file': {} }, 'pl', files, { n: 1 }), '{n} file');
});

test('values are filled in, numbers for the locale, and doubled braces are braces', () => {
	assert.equal(fill('{name} supprimé', { name: 'Notes' }, 'fr-CA'), 'Notes supprimé');
	assert.equal(fill('{n} outils', { n: 1234.5 }, 'fr-CA'), '1 234,5 outils');
	assert.equal(fill('{n} tools', { n: 1234.5 }, 'en-CA'), '1,234.5 tools');
	assert.equal(fill('{{name}} is {name}', { name: 'x' }, 'en-CA'), '{name} is x');
	assert.equal(fill('{missing} stays', {}, 'en-CA'), '{missing} stays');
	assert.equal(fill('No values', null, 'en-CA'), 'No values');
});

test('the engine’s text keeps its braces: only a value given is filled in', () => {
	assert.equal(fill('Write {{ and }} for a brace itself.', null, 'en-CA', false), 'Write {{ and }} for a brace itself.');
	assert.equal(fill('In {files}; {{ and }} for a brace', { files: '~/files' }, 'en-CA', false), 'In ~/files; {{ and }} for a brace');
	assert.equal(fill('Send {"q": "cats"} to {url}', { url: 'x' }, 'en-CA', false), 'Send {"q": "cats"} to x');
});

test('parts split a translation at its values', () => {
	assert.deepEqual(split('Open {link} or {{not}}', { link: 'Chats' }), ['Open ', { name: 'link', value: 'Chats' }, ' or {not}']);
	assert.deepEqual(split('{a}{b}', null), [
		{ name: 'a', value: undefined },
		{ name: 'b', value: undefined }
	]);
});

test('Automatic finds the language the browser wants most', () => {
	const have = ['en-CA', 'fr-CA'];
	assert.equal(matchLanguage(['fr-CA'], have), 'fr-CA');
	assert.equal(matchLanguage(['fr-FR', 'en-US'], have), 'fr-CA');
	assert.equal(matchLanguage(['en-US', 'fr-CA'], have), 'en-CA');
	assert.equal(matchLanguage(['de-DE'], have), undefined);
});

test('the pseudo-language accents, lengthens and brackets the English, and keeps its values', () => {
	assert.equal(pseudo('{n} tools'), '[{n} ţööļš ···]');
	assert.equal(pseudo('Open {link} or {{not}}'), '[Öþéñ {link} öŕ {{ñöţ}} ·······]');
	assert.equal(fill(pseudo('Deleted {name}'), { name: 'Notes' }, 'en-CA'), '[Ðéļéţéð Notes ·····]');
});

test("a description's wrapped lines are joined, its paragraphs kept", () => {
	assert.equal(unwrapped('Plays the sound\nin the window.\n\nMute silences\nit.'), 'Plays the sound in the window.\n\nMute silences it.');
	assert.equal(unwrapped('One line.'), 'One line.');
});
