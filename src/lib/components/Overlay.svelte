<script lang="ts">

    import { fade } from 'svelte/transition';

    interface Props {
        blur?:          boolean;
        blur_strength?:  string;
        onclick?: () => void;
    }

    let {
        blur,
        blur_strength = 'var(--blur-normal)',
        onclick,
    }: Props = $props();

</script>

<div
    class="overlay"
    style:backdrop-filter={blur ? `blur(${blur_strength})` : undefined}
    role="presentation"
    transition:fade
    {onclick}
></div>

<style>

    .overlay {
        position: fixed;
        inset: 0;
        z-index: var(--z-overlay);
        background-color: var(--colour-bg-overlay);
    }

</style>