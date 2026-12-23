<!-- A QR code of `value` (`uqr`'s encoder), drawn as an SVG that scales without blurring: setup's
     authenticator link (docs/architecture/sign-in/account.md#setup). Always dark on light, in
     either theme: not every reader reads one inverted. -->
<script lang="ts">

    import { encode } from 'uqr';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value:       string;
        /** Its width and height, quiet zone included. */
        size?:       string;
        aria_label?: string;
    }

    let {
        value,
        size       = '12rem',
        aria_label: given_aria_label,
    }: Props = $props();
    const aria_label = $derived(given_aria_label ?? t('QR code'));

    // The quiet zone the standard asks for: four modules on each side.
    const qr   = $derived(encode(value, { ecc: 'M', border: 4 }));
    const path = $derived.by(() => {
        let d = '';
        qr.data.forEach((row, y) => row.forEach((dark, x) => { if (dark) d += `M${x} ${y}h1v1h-1z`; }));
        return d;
    });

</script>

<svg
    class="qr"
    style="--qr-size: {size};"
    viewBox="0 0 {qr.size} {qr.size}"
    shape-rendering="crispEdges"
    role="img"
    aria-label={aria_label}
>
    <rect width={qr.size} height={qr.size} fill="#fff" />
    <path d={path} fill="#000" />
</svg>

<style>

    .qr {
        width:         var(--qr-size);
        height:        var(--qr-size);
        border-radius: var(--radius-md);
        flex-shrink:   0;
    }

</style>
