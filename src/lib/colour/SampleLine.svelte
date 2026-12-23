<!-- Sample's line along the bottom of a picture's canvas (docs/editors/image-viewer.md#looking-at-an-image),
     the Image Viewer's and the Media Player's: the pixel's X and Y, Y counted from the bottom as
     Blender counts, its R, G, B and A as stored (0 to 255, or a float's values to three places),
     and its colour as the view shows it, with its hex. -->
<script lang="ts" module>

    export interface Sampled {
        x: number;
        y: number;
        /** Eight bits a channel, as stored. */
        bytes: number[] | null;
        /** A floating-point image's values, as stored, premultiplied. */
        values: number[] | null;
    }

</script>

<script lang="ts">

    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import { displayed, toLinear, type RGB, type ViewSettings } from './view-transform.ts';

    interface Props {
        sample:   Sampled;
        settings: ViewSettings;
    }

    let { sample, settings }: Props = $props();

    const num = (n: number) => n.toLocaleString(locale());
    /** A channel as stored: 0 to 255, or a float's value to three places. */
    const channel = (s: Sampled, i: number) =>
        s.values ? s.values[i].toLocaleString(locale(), { minimumFractionDigits: 3, maximumFractionDigits: 3 }) : String(s.bytes?.[i] ?? '');

    /** Its colour as the view shows it, as hex: a float's straightened, a picture's made linear. */
    function hex(s: Sampled): string {
        let linear: RGB;
        if (s.values) {
            const a = s.values[3];
            linear = s.values.slice(0, 3).map((v) => (a > 0 ? v / a : v)) as RGB;
        } else linear = (s.bytes ?? [0, 0, 0]).slice(0, 3).map((b) => toLinear(b / 255)) as RGB;
        const out = displayed(linear.map((v) => (Number.isFinite(v) ? v : 0)) as RGB, settings);
        return `#${out.map((v) => Math.round(v * 255).toString(16).padStart(2, '0')).join('').toUpperCase()}`;
    }

    const colour = $derived(hex(sample));

</script>

<div class="sl" translate="no">
    <span>{t('X: {x}', { x: num(sample.x) })}</span>
    <span>{t('Y: {y}', { y: num(sample.y) })}</span>
    <span class="sl-r">{t('R {n}', { n: channel(sample, 0) })}</span>
    <span class="sl-g">{t('G {n}', { n: channel(sample, 1) })}</span>
    <span class="sl-b">{t('B {n}', { n: channel(sample, 2) })}</span>
    <span>{t('A {n}', { n: channel(sample, 3) })}</span>
    <span class="sl-swatch" style:background={colour}></span>
    <span>{colour}</span>
</div>

<style>

    .sl {
        position:        absolute;
        inset-inline:    0;
        bottom:          0;
        display:         flex;
        align-items:     center;
        gap:             var(--space-sm);
        padding:         var(--space-3xs) var(--space-sm);
        background:      var(--colour-bg-surface-raised);
        border-top:      var(--border-width-sm) solid var(--colour-border-default);
        color:           var(--colour-text-primary);
        font-family:     var(--font-family-mono);
        font-size:       var(--font-size-xs);
        pointer-events:  none;
    }

    .sl-r { color: var(--colour-feedback-error-text); }
    .sl-g { color: var(--colour-feedback-success-text); }
    .sl-b { color: var(--colour-feedback-info-text); }

    .sl-swatch {
        width:         0.75rem;
        height:        0.75rem;
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-xs);
    }

</style>
