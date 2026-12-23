<!-- The design system's other containers as a widget's (./media.ts): an Accordion, a section per
     component inside, named by its Sections; a Form (./FormWidget.svelte); a Carousel, a sliding
     strip of them; and a Masonry Grid, columns of them without rows. What each holds is drawn by ./WidgetNode.svelte through
     `inside`. In Edit mode every section is open, so what's in it can be picked; on a published page every
     section is drawn, closed ones marked, for the site's script to open. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Accordion from '#lib/components/Accordion.svelte';
    import MasonryGrid from '#lib/components/MasonryGrid.svelte';
    import Swiper from '#lib/components/Swiper.svelte';
    import SwiperContent from '#lib/components/SwiperContent.svelte';
    import SwiperControl from '#lib/components/SwiperControl.svelte';
    import FormWidget from './FormWidget.svelte';
    import { scaled } from './layout-style.ts';
    import { listOf, type LayoutComponent, type WidgetInstance } from './layouts.svelte.ts';

    interface Props {
        inst:   WidgetInstance;
        c:      LayoutComponent;
        edit:   boolean;
        kids:   LayoutComponent[];
        /** Draws components inside it, or says it's empty in Edit mode. */
        inside: Snippet<[LayoutComponent[]]>;
    }

    let { inst, c, edit, kids, inside }: Props = $props();

    /** On a published page, where the site's script opens sections and slides
        (docs/library/sites/forms.md#what-a-visitor-can-use). */
    const site = $derived(inst.scope.startsWith('publish'));

    const p = (id: string) => inst.prop(c, id);
    /** Pixels, within reason. */
    const px = (id: string, least: number, at: number) => {
        const n = Math.round(Number(p(id)));
        return Math.max(least, Math.min(2048, Number.isFinite(n) ? n : at));
    };

    // ── Accordion ────────────────────────────────────────────────────────────

    const labels = $derived(c.type === 'accordion' ? listOf(p('labels')).map((x) => String(x)) : []);

    /** The sections opened or closed here, by index; one not yet is open if it's the first and
        First Open is on. */
    let opened = $state<Record<number, boolean>>({});
    const isOpen = (i: number) => edit || (opened[i] ?? (i === 0 && !!p('first')));

    function setOpen(i: number, open: boolean) {
        if (edit) return;
        if (open && !p('several')) {
            const all: Record<number, boolean> = {};
            for (let k = 0; k < kids.length; k++) all[k] = false;
            opened = { ...all, [i]: true };
        } else opened = { ...opened, [i]: open };
    }

</script>

{#if c.type === 'accordion'}
    <div class="cw-sections" data-jig-moves={site ? 'accordion' : undefined} data-several={site && p('several') ? '' : undefined}>
        {#each kids as k, i (k.id)}
            <Accordion keep={site} label={labels[i] || t('Section {n}', { n: i + 1 })} bind:open={() => isOpen(i), (v) => setOpen(i, v)}>
                {@render inside([k])}
            </Accordion>
        {/each}
        {#if !kids.length}{@render inside([])}{/if}
    </div>
{:else if c.type === 'form'}
    <FormWidget {inst} {c} {edit} {kids} {inside} />
{:else if c.type === 'carousel'}
    <div class="cw-carousel" data-jig-moves={site ? 'carousel' : undefined}>
    <Swiper settings={{ item_width: px('item_width', 48, 224), space_between: px('space', 0, 16), hide_navigation_buttons: !p('buttons') }}>
        <SwiperContent>
            {@render inside(kids)}
        </SwiperContent>
        <div class="cw-buttons"><SwiperControl /></div>
    </Swiper>
    </div>
{:else if c.type === 'masonry'}
    {#if kids.length}
        <MasonryGrid responsive={false} columns={Math.max(1, Math.min(12, px('columns', 1, 3)))} gap={scaled(p, 'gap', 'space') || '0px'}>
            {#each kids as k (k.id)}
                <div class="cw-brick">{@render inside([k])}</div>
            {/each}
        </MasonryGrid>
    {:else}
        {@render inside([])}
    {/if}
{/if}

<style>

    .cw-sections {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .cw-carousel { width: 100%; }

    .cw-buttons {
        display:         flex;
        justify-content: flex-end;
    }

    /* A brick is its component's column. */
    .cw-brick > :global(.wn) { width: 100%; }

</style>
