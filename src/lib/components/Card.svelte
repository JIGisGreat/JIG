<script lang="ts">

    import type { Snippet } from 'svelte';
    import type { TextAlignList } from "../config/properties.ts";
	import SubHeading from './SubHeading.svelte';

    interface Props {
        children:       Snippet;
        title?:         string;
        size?:          string;
        icon?:          string;
        icon_colour?:   string;
        align?:         TextAlignList;
        blur?:          boolean;
        outline?:       boolean;
        glow?:          boolean;
        gradient?:      boolean;
        bgcolour?:      string;
        bgopacity?:     string;
        /** Dense, for widgets and panels: small padding and radius, no minimum width. */
        compact?:       boolean;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        children,
        title,
        size        = 'var(--font-size-md)',
        icon        = 'lucide:circle-small',
        icon_colour = 'var(--colour-text-primary)',
        align       = 'left',
        blur        = true,
        outline     = true,
        glow        = true,
        gradient    = true,
        bgcolour    = 'var(--colour-box-inner)',
        bgopacity   = 'var(--opacity-100)',
        compact     = false,
    }: Props = $props();

</script>

<div
    class="card text-{align}"
    class:is-compact={compact}
    class:background-blur={blur}
    class:active-outline={outline}
    class:active-glow={glow}
    class:background-gradient={gradient}
    style="--card-colour: {bgcolour}; --card-opacity: {bgopacity}; {surface ?? ''}"
>
    {#if title}
        <SubHeading text={title} size={size} icon={icon} icon_colour={icon_colour}/>
    {/if}
    {@render children()}
</div>

<style>

    .card {
        display: flex;
        flex-direction: column;
        min-width: var(--breakpoint-xs);
        flex: 1;
        gap: var(--space-md);
        padding: var(--space-2xl);
        border-radius: calc(var(--radius-lg) * var(--box-roundness));
        border: var(--border-width-sm) solid var(--colour-box-outline);
        background-color: color-mix(in srgb, var(--card-colour) calc(var(--card-opacity) * 100%), transparent);
        color: var(--colour-box-text);
    }

    .card.is-compact {
        min-width:     0;
        gap:           var(--space-xs);
        padding:       var(--space-sm);
    }

</style>