<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        size?:      string;
        colour?:    string;
        thickness?: string;
    }

    let {
        size      = 'var(--space-xl)',
        colour    = 'var(--colour-accent)',
        thickness = 'var(--border-width-md)',
    }: Props = $props();

</script>

<div
    class="spinner"
    role="status"
    aria-label={t('Loading')}
    style="--spinner-size: {size}; --spinner-colour: {colour}; --spinner-thickness: {thickness};"
></div>

<style>

    .spinner {
        display: inline-block;
        width: var(--spinner-size);
        height: var(--spinner-size);
        border-radius: var(--radius-circle);
        border: var(--spinner-thickness) solid color-mix(in srgb, var(--spinner-colour) 20%, transparent);
        border-top-color: var(--spinner-colour);
        animation: spin 0.8s linear infinite;
    }

    @keyframes spin {
        to { transform: rotate(360deg); }
    }

</style>