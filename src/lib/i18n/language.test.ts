/* The language chosen and the catalogue shown (docs/architecture/i18n/language.md#the-language),
   run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ALL, AUTOMATIC, ENGLISH, Loader, PSEUDO, PSEUDO_RTL, automatic, directionOf, savedTranslation } from './language.ts';

test('Automatic matches the browser, its dates in the language the text matched', () => {
	const have = [ENGLISH, 'fr-CA'];
	assert.deepEqual(automatic(['fr-FR', 'en-US'], have), { text: 'fr-CA', locale: 'fr-FR' });
	// German has no text, so French, and its dates French too, not German.
	assert.deepEqual(automatic(['de-DE', 'fr-FR'], have), { text: 'fr-CA', locale: 'fr-FR' });
	assert.deepEqual(automatic(['en-US', 'fr-CA'], have), { text: ENGLISH, locale: 'en-US' });
	// No match: English text, the browser's first language's dates.
	assert.deepEqual(automatic(['de-DE'], [ENGLISH]), { text: ENGLISH, locale: 'de-DE' });
	assert.deepEqual(automatic([], have), { text: ENGLISH, locale: ENGLISH });
	assert.deepEqual(automatic(['not a tag!'], have), { text: ENGLISH, locale: ENGLISH });
});

test('saved settings are taken, a language with no text becoming Automatic', () => {
	const now = { language: 'fr-CA', translate: { ...ALL } };
	const known = (language: string) => language === ENGLISH || language === 'fr-CA';
	assert.deepEqual(savedTranslation(null, now, known), now);
	assert.equal(savedTranslation({ language: 'de-DE' }, now, known).language, AUTOMATIC);
	assert.equal(savedTranslation({ language: AUTOMATIC }, now, known).language, AUTOMATIC);
	assert.equal(savedTranslation({ language: ENGLISH }, now, known).language, ENGLISH);
	// Each kind is translated unless saved as not; what's missing keeps what's there.
	const taken = savedTranslation({ translate: { tooltips: false } as never }, now, known);
	assert.deepEqual(taken, { language: 'fr-CA', translate: { ...ALL, tooltips: false } });
});

/** A loader over catalogues that load when `finish` is called, and what it's shown. */
function loading() {
	const pending = new Map<string, (c: string) => void>();
	const shown: [string, string | null][] = [];
	const loader = new Loader<string>(
		ENGLISH,
		(language) => (language === ENGLISH ? undefined : new Promise<string>((done) => pending.set(language, done))),
		(language, catalogue) => shown.push([language, catalogue])
	);
	const finish = async (language: string) => {
		pending.get(language)?.(`${language} catalogue`);
		await new Promise((r) => setTimeout(r));
	};
	return { loader, shown, finish };
}

test('a catalogue is shown once it loads', async () => {
	const { loader, shown, finish } = loading();
	loader.want('fr-CA');
	assert.deepEqual(shown, []);
	await finish('fr-CA');
	assert.deepEqual(shown, [['fr-CA', 'fr-CA catalogue']]);
	loader.want(ENGLISH);
	assert.deepEqual(shown.at(-1), [ENGLISH, null]);
});

test('a catalogue that loads after the language changed back is dropped', async () => {
	const { loader, shown, finish } = loading();
	loader.want('fr-CA');
	loader.want(ENGLISH); // back to the one shown before it loaded
	await finish('fr-CA');
	assert.deepEqual(shown, []);
	// And asked for again, it loads again.
	loader.want('fr-CA');
	await finish('fr-CA');
	assert.deepEqual(shown, [['fr-CA', 'fr-CA catalogue']]);
});

test('a catalogue that loads after another was asked for is dropped', async () => {
	const { loader, shown, finish } = loading();
	loader.want('fr-CA');
	loader.want('de-DE');
	await finish('fr-CA');
	await finish('de-DE');
	assert.deepEqual(shown, [['de-DE', 'de-DE catalogue']]);
});

test('a language is written right to left by its script, or its likely one', () => {
	for (const tag of ['ar', 'ar-EG', 'he-IL', 'fa', 'ur-PK', 'az-Arab', 'yi', PSEUDO_RTL]) assert.equal(directionOf(tag), 'rtl', tag);
	for (const tag of [ENGLISH, 'fr-CA', 'az', 'az-Latn', 'zh-Hant', 'ja', PSEUDO, 'not a tag!']) assert.equal(directionOf(tag), 'ltr', tag);
});
