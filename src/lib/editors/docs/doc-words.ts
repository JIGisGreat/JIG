/* The Docs editor's words for what the engine names: the map's first group has none. Group names
   and titles are the docs' own, in English, as the docs aren't translated
   (docs/architecture/i18n/engine.md#what-isnt-translated). */

import { t } from '#lib/i18n/i18n.svelte.ts';

/** A group's heading: the first group's is the editor's own. */
export const groupName = (name: string): string => name || t('Getting Started');
