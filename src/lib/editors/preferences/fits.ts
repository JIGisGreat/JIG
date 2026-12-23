/* Whether a model runs on this machine, in words (docs/ai/models/model-store.md): a GGUF
   model's place, with the context that fits, and an image model file's
   (docs/ai/models/image-runtime.md#will-it-fit). */

import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { bytes } from '#lib/utils/bytes.ts';
import type { Fits, ImagePlace, Place } from './store.svelte.ts';

export const size = (n: number) => bytes(n);
/** A context length in tokens, "32K" for 32,768. */
export const tokens = (n: number) => (n >= 1024 ? t('{n}K', { n: Math.round(n / 1024) }) : n.toLocaleString(locale()));

export const PLACES = {
    gpu: { icon: 'lucide:circle-check', tone: 'ok', get text() { return t('Fits on the GPU'); } },
    fp8: { icon: 'lucide:circle-check', tone: 'ok', get text() { return t('Fits in fp8'); } },
    partly: { icon: 'lucide:circle-alert', tone: 'warn', get text() { return t('Fits, partly on the CPU (slower)'); } },
    cpu: { icon: 'lucide:cpu', tone: 'warn', get text() { return t('Runs on the CPU (slower)'); } },
    none: { icon: 'lucide:circle-x', tone: 'bad', get text() { return t("Won't fit"); } },
    unknown: { icon: 'lucide:circle-help', tone: 'quiet', get text() { return t("This machine's memory can't be read"); } }
} as const;

// It fits with the GPU to itself, but other programs use too much of it now.
const LIMITED = { icon: 'lucide:circle-alert', tone: 'warn' } as const;

export const placeIcon = (p: Place) => (p.alone && p.alone.where !== p.where ? LIMITED : PLACES[p.where]);

function fitsText(f: Fits): string {
    if ((f.where !== 'gpu' && f.where !== 'cpu') || !f.context) return PLACES[f.where].text;
    const n = tokens(f.context);
    if (f.where === 'gpu') return f.whole ? t('Fits on the GPU, its whole context') : t('Fits on the GPU, up to {n} of context', { n });
    return f.whole ? t('Runs on the CPU (slower), its whole context') : t('Runs on the CPU (slower), up to {n} of context', { n });
}

export function placeText(p: Place): string {
    if (!p.alone) return fitsText(p);
    if (p.alone.where !== p.where) return t('{fits}, limited now by other programs', { fits: fitsText(p.alone) });
    if (p.alone.whole) return t('{fits} now, its whole context with the GPU to itself', { fits: fitsText(p) });
    return t('{fits} now, {n} with the GPU to itself', { fits: fitsText(p), n: tokens(p.alone.context ?? 0) });
}

export function placeTip(p: Place): string {
    if (!p.alone) return placeText(p);
    return tip('Other programs are using the GPU’s memory. Now: {now}. With the GPU to itself: {alone}.', { now: fitsText(p), alone: fitsText(p.alone) });
}

// An image model's parts run one at a time, so each is judged alone, with a picture's working
// memory; one on the CPU takes minutes a picture.
export function imagePlaceText(p: ImagePlace): string {
    if (p.where === 'cpu') return t('Runs on the CPU (minutes a picture)');
    if (p.where === 'fp8') return t('Fits in fp8 (Weight Type), not as it is');
    return PLACES[p.where].text;
}
