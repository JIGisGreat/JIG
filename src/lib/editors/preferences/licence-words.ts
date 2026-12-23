/* A model's licence in words (docs/architecture/safeguards/generated-media.md#licences), as the
   engine's `terms` word them, the one place they're worded (`runtimes/licences.py`): each
   restriction, and the licence on one line, translated here as the engine's messages are. For
   Add Model's listing, a model's details and its line's tooltip. */

import { engineText, type EngineMessage } from '#lib/app/errors.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** What a model's card says of its licence, as the engine works it out. */
export interface LicenceTerms {
	/** Its name as the card gives it; null from Civitai, which names none. */
	licence: string | null;
	restrictions: string[];
	/** Whether its card said anything of it. */
	known: boolean;
	/** Each restriction in words, the engine's messages. */
	words: EngineMessage[];
	/** The licence on one line: "Licence: cc-by-nc-4.0, not for commercial use", or that it
	    isn't known. */
	line: EngineMessage;
}

/** Each restriction in words. */
export const restrictionWords = (terms: LicenceTerms): string[] =>
	terms.words.map((w) => engineText('', w, t.engine));

/** The licence on one line, for a tooltip and where it isn't known. */
export const licenceTip = (terms: LicenceTerms): string => engineText('', terms.line, t.engine);
