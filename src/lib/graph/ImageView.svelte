<!-- Pictures where a value is shown (ValueView.svelte, docs/graph/images/image-values.md#preview):
     one at the width it's given, its shape kept; a list as a grid, the first 16 and how many more.
     Clicking one shows it full size; right-clicking it offers Copy Reference and Save As. A grid's
     are thumbnails, so a grid of large pictures loads quickly. -->
<script lang="ts">

    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { imageItems, imageUrl, imageView, thumbUrl } from './images.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        refs: string[];
    }

    let { refs }: Props = $props();

    const SHOWN = 16;
    const shown = $derived(refs.slice(0, SHOWN));
    // Swept from the cache, or never there: said rather than drawn broken.
    let gone = $state<Record<string, boolean>>({});

    function menu(e: MouseEvent, ref: string) {
        e.preventDefault();
        e.stopPropagation();
        openContextMenu(e.clientX, e.clientY, imageItems(ref), t('Image'));
    }

</script>

<div class="iv" class:iv--grid={refs.length > 1}>
    {#each shown as ref, i (i)}
        {#if gone[ref]}
            <div class="iv-gone">{t('The image is gone: run the node that made it again.')}</div>
        {:else}
            <button
                type="button"
                class="iv-item"
                aria-label={t('View full size')}
                data-tooltip={tip('View full size')}
                onclick={() => (imageView.shown = ref)}
                oncontextmenu={(e) => menu(e, ref)}
            >
                <img src={refs.length > 1 ? thumbUrl(ref, 256) : imageUrl(ref)} alt="" loading="lazy" decoding="async" draggable="false" onerror={() => (gone[ref] = true)} />
            </button>
        {/if}
    {/each}
</div>
{#if refs.length > SHOWN}
    <div class="iv-more">{t(['and {n} more', 'and {n} more'], { n: refs.length - SHOWN })}</div>
{/if}

<style>

    .iv { display: block; }

    .iv--grid {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(4rem, 1fr));
        gap:                   var(--space-3xs);
    }

    .iv-item {
        display:    block;
        width:      100%;
        padding:    0;
        border:     none;
        background: none;
        cursor:     zoom-in;
    }

    .iv-item:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .iv-item img {
        display:    block;
        width:      100%;
        height:     auto;
        max-height: 32rem;
        object-fit: contain;
    }

    /* Squares in a grid, so rows line up. */
    .iv--grid .iv-item img {
        aspect-ratio: 1;
        object-fit:   cover;
    }

    .iv-gone,
    .iv-more { color: var(--colour-text-tertiary); }

    .iv-more { margin-top: var(--space-3xs); }

</style>
