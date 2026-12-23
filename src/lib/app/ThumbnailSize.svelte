<!-- A header's thumbnail size, left of its display buttons while thumbnails show: 16 to 256
     pixels in powers of 2, as Blender's File Browser's Thumbnail Size, kept in the area (its
     `thumbnails` view option). When the header doesn't fit what it holds, the slider folds into
     a button that opens it in a popover, as the filters' does, and comes back once the header is
     as wide as it needed. The File Browser's and the Resource Manager's headers. -->
<script lang="ts">

    import FilterButton from '#lib/components/FilterButton.svelte';
    import Slider from '#lib/components/Slider.svelte';
    import { THUMBNAIL_SIZES } from './editors.ts';
    import { setView } from './interface.svelte.ts';
    import type { AreaLeaf } from './layout.svelte.ts';
    import { thumbnailSize } from './list-view.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    const SIZES: readonly number[] = THUMBNAIL_SIZES;
    const size = $derived(thumbnailSize(area));
    const set = (i: number) => setView(area, 'thumbnails', String(SIZES[i]));
    const text = (i: number) => t('{n} px', { n: SIZES[i] });

    let anchor: HTMLDivElement | undefined = $state();
    let folded = $state(false);

    // Fold when the header overflows, keeping the width it needed with the slider; unfold once
    // it has that, so the two never take turns.
    $effect(() => {
        const header = anchor?.closest<HTMLElement>('[role="toolbar"]');
        if (!header) return;
        let needed = 0;
        const check = () => {
            if (!folded && header.scrollWidth > header.clientWidth + 1) {
                needed = header.scrollWidth;
                folded = true;
            } else if (folded && header.clientWidth >= needed) folded = false;
        };
        const watch = new ResizeObserver(check);
        watch.observe(header);
        for (const part of header.children) watch.observe(part);
        return () => watch.disconnect();
    });

</script>

<div class="ts" bind:this={anchor}>
    {#if folded}
        <FilterButton icon="lucide:image" heading={t('Thumbnail Size')}>
            <Slider show_value aria_label={t('Thumbnail size')} min={0} max={SIZES.length - 1} value={SIZES.indexOf(size)} value_text={text} onchange={set} />
        </FilterButton>
    {:else}
        <Slider
            compact
            min={0}
            max={SIZES.length - 1}
            value={SIZES.indexOf(size)}
            aria_label={t('Thumbnail size')}
            tooltip={tip('Thumbnail size: {n} px', { n: size })}
            value_text={text}
            onchange={set}
        />
    {/if}
</div>

<style>

    .ts { display: contents; }

</style>
