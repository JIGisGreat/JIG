<!-- The icon picker's grid (IconPicker.svelte): drawn a page at a time as it's scrolled, since a
     tab or a search can hold a thousand icons and each is an SVG. Starts again at the top when
     what it shows changes. -->
<script lang="ts">

    import Icon from './Icon.svelte';
    import { Paging } from './paging.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        icons:  string[];
        /** The icon chosen, marked. */
        value:  string;
        onpick: (icon: string) => void;
    }

    let { icons, value, onpick }: Props = $props();

    let scroller: HTMLDivElement | undefined = $state();
    // A few screens of the grid at a time, from the first icon (paging.svelte.ts).
    const paging = new Paging(160, 0, () => scroller);

    $effect(() => {
        void icons;
        paging.reset();
        if (scroller) scroller.scrollTop = 0;
    });

    const drawn = $derived(paging.slice(icons));

    const name = (icon: string) => icon.split(':').pop()?.replace(/-/g, ' ') ?? icon;

</script>

<div class="ig" role="listbox" aria-label={t('Icons')} bind:this={scroller}>
    {#each drawn as icon (icon)}
        <button
            type="button"
            class="ig-item"
            class:is-active={icon === value}
            role="option"
            aria-selected={icon === value}
            aria-label={name(icon)}
            data-tooltip={name(icon)}
            translate="no"
            onclick={() => onpick(icon)}
        >
            <Icon {icon} size="1.1rem" colour="currentColor" />
        </button>
    {:else}
        <div class="ig-empty">{t('No icons match.')}</div>
    {/each}
    {#if drawn.length < icons.length}
        <div class="ig-more" {@attach paging.more}></div>
    {/if}
</div>

<style>

    .ig {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(2rem, 1fr));
        grid-auto-rows:        min-content;
        align-content:         start;
        gap:                   var(--space-3xs);
        height:                20rem;
        min-width:             0;
        overflow-y:            auto;
    }

    .ig-item {
        display:         flex;
        align-items:     center;
        justify-content: center;
        aspect-ratio:    1;
        border:          none;
        border-radius:   var(--radius-md);
        background:      transparent;
        color:           var(--colour-text-secondary);
        cursor:          pointer;
    }

    .ig-item:hover          { background: var(--colour-state-hover); color: var(--colour-text-primary); }
    .ig-item:focus-visible  { box-shadow: var(--shadow-focus-ring); outline: none; }
    .ig-item.is-active      { background: var(--colour-primary-subtle); color: var(--colour-primary); }

    .ig-more {
        grid-column: 1 / -1;
        height:      1px;
    }

    .ig-empty {
        grid-column: 1 / -1;
        color:       var(--colour-text-tertiary);
        font-size:   var(--font-size-xs);
    }

</style>
