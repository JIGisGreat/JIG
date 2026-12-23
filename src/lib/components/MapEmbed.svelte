<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        src:      string;
        title?:   string;
        ratio?:   '1:1' | '4:3' | '16:9' | '21:9';
        rounded?: boolean;
        /** The frame's sandbox, as HTML's attribute: what the page in it may do. */
        sandbox?: string;
    }

    let {
        src,
        title: given_title,
        ratio   = '16:9',
        rounded = false,
        sandbox,
    }: Props = $props();
    const title = $derived(given_title ?? t('Map'));

    const ratio_map: Record<string, string> = {
        '1:1':  '1 / 1',
        '4:3':  '4 / 3',
        '16:9': '16 / 9',
        '21:9': '21 / 9',
    };

</script>

<div
    class="me-root"
    class:me-rounded={rounded}
    style="aspect-ratio: {ratio_map[ratio]};"
>
    <iframe
        class="me-frame"
        {src}
        {title}
        {sandbox}
        loading="lazy"
        referrerpolicy="no-referrer-when-downgrade"
        allowfullscreen
    ></iframe>
</div>

<style>

    .me-root {
        position:   relative;
        overflow:   hidden;
        width:      100%;
        background: var(--colour-bg-base);
        border:     var(--border-width-sm) solid var(--colour-border-default);
    }

    .me-rounded {
        border-radius: var(--radius-xl);
    }

    .me-frame {
        position: absolute;
        inset:    0;
        width:    100%;
        height:   100%;
        border:   none;
    }

</style>
