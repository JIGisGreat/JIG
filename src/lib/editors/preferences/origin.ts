/* Where a model came from, in words (docs/ai/models/model-store.md#where-a-model-came-from): the
   store's line and its tooltip, and what OriginDetails shows. */

import type { ModelOrigin } from './store.svelte.ts';
import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { licenceTip } from './licence-words.ts';

export const originDay = (o: ModelOrigin) =>
    new Date(`${o.added}T00:00`).toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' });

/** "Downloaded from hf.co/unsloth/Qwen3-8B-GGUF". */
export function originText(o: ModelOrigin): string {
    const name = o.name || o.source;
    if (o.how === 'downloaded') return t('Downloaded from {name}', { name });
    if (o.how === 'imported') return t('Added from {name}', { name });
    if (o.how === 'uploaded') return t('Uploaded as {name}', { name });
    if (o.how === 'converted') return t('Converted from {name}', { name });
    return t('From {name}', { name });
}

/** Its card's details and the day, one line each, for a tooltip. */
export function originTip(o: ModelOrigin): string {
    const c = o.card;
    return [
        tip('{origin}, {day}', { origin: originText(o), day: originDay(o) }),
        o.terms ? licenceTip(o.terms) : c?.licence && tip('Licence: {licence}', { licence: c.licence }),
        c?.base_model && tip('Base model: {model}', { model: c.base_model }),
        c?.trigger_words.length && tip('Trigger words: {words}', { words: c.trigger_words.join(', ') }),
        c?.description
    ].filter(Boolean).join('\n');
}

/** Whether Add Model can list where it came from again: a repository, a Civitai model or a link,
    or a repository it was converted from. */
export const listable = (o: ModelOrigin) => o.how === 'downloaded' || (o.how === 'converted' && !!o.link);
