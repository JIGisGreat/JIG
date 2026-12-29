<!-- A Repeat component (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item):
     for each item of the list it's bound to, another widget, each in a scope of its own inside the
     one that holds it, the item's fields setting the parameters they name; or with no widget
     chosen, the components inside it, bound to the item's fields by `item` bindings
     (./item-instance.svelte.ts). In a column, a wrapping row or a grid, fewer columns on a phone. In Edit mode a widget's is
     one component, selected whole, its insides inert; its own components are edited in the first
     item, the rest drawn inert. A long list is drawn as it comes near the view, a batch at a time,
     since 500 items took half a second at once. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { gridColumns, scaled } from './layout-style.ts';
    import { findLayout, layouts, listOf, loadLayouts, type LayoutComponent, type WidgetInstance } from './layouts.svelte.ts';
    import { nestedNote } from './nesting.ts';
    import { ItemInstance } from './item-instance.svelte.ts';
    import WidgetView from './WidgetView.svelte';
    import WidgetNode from './WidgetNode.svelte';

    interface Props {
        inst:      WidgetInstance;
        c:         LayoutComponent;
        edit:      boolean;
        /** The components inside it, repeated when it shows no widget. */
        kids:      LayoutComponent[];
        marked:    ReadonlySet<string>;
        onselect?: (id: string, e: MouseEvent) => void;
        onmenu?:   (e: MouseEvent, id: string) => void;
    }

    let { inst, c, edit, kids, marked, onselect, onmenu }: Props = $props();

    /** Its own components, repeated, rather than another widget. */
    const own = $derived(!c.widget);

    if (!layouts.loaded) void loadLayouts();

    const p = (id: string) => inst.prop(c, id);

    const why = $derived((own ? '' : nestedNote(inst, c, edit)) || inst.postsNote(c));
    /** Inside JIG, a Posts list's items each open their post, but for a click on a control of
        their own. */
    const opens = $derived(!edit && inst.listsPosts(c));

    function open(e: MouseEvent | KeyboardEvent, i: number) {
        if (e instanceof KeyboardEvent && e.key !== 'Enter') return;
        const at = e.target instanceof Element ? e.target.closest('a, button, input, select, textarea, [role="button"], [contenteditable]') : null;
        if (at && at !== e.currentTarget) return;
        inst.openPost(c, items[i]);
    }
    const items = $derived(listOf(p('items')));
    const direction = $derived(String(p('direction') ?? 'column'));
    /** Its columns, and on a phone its Columns on a Phone (WidgetNode's rule for a Grid). */
    const grid = $derived(gridColumns(p));
    const columns = $derived(grid.columns);
    const narrow = $derived(grid.narrow);
    const gap = $derived(scaled(p, 'gap', 'space') || '0');

    const widget = () => findLayout(c.widget);

    /** Drawn at first, and added each time the end of what's drawn comes near the view; all
        at once when it's drawn still, printed or published, where nothing scrolls. */
    const BATCH = 40;
    let count = $state(BATCH);
    const drawn = $derived(inst.still ? items : items.slice(0, count));
    let end = $state<HTMLElement>();

    // The end of what's drawn, watched within a screen of the view of what scrolls it; watched
    // again after each batch, since the observer says only when that changes.
    $effect(() => {
        void count;
        if (!end) return;
        let root: HTMLElement | null = end.parentElement;
        while (root && !/(auto|scroll)/.test(getComputedStyle(root).overflowY)) root = root.parentElement;
        const seen = new IntersectionObserver((es) => {
            if (es.some((e) => e.isIntersecting)) count += BATCH;
        }, { root, rootMargin: '100% 0px' });
        seen.observe(end);
        return () => seen.disconnect();
    });

</script>

{#snippet item_of(i: number, body: Snippet)}
    {#if opens}
        <div class="rw-item rw-opens" class:rw-own={own} role="link" tabindex="0" onclick={(e) => open(e, i)} onkeydown={(e) => open(e, i)}>{@render body()}</div>
    {:else}
        <div class="rw-item" class:rw-own={own} inert={edit && own && i > 0}>{@render body()}</div>
    {/if}
{/snippet}

{#if own && !kids.length}
    {#if edit}<div class="rw-note">{t('Nothing to repeat yet: add components inside it, or choose a widget in the sidebar.')}</div>{/if}
{:else if why}
    <div class="rw-note">{why}</div>
{:else if own && !items.length && edit}
    <!-- No items yet: its components are drawn once to be edited, an item's fields empty. -->
    <div class="rw rw--{direction}" style="gap: {gap}; --rw-columns: {columns}; --rw-narrow-columns: {narrow}">
        <div class="rw-item rw-own">{#each kids as k (k.id)}<WidgetNode {inst} c={k} {edit} {marked} {onselect} {onmenu} />{/each}</div>
    </div>
    <div class="rw-note">{t('No items to repeat yet: bind Items to a list, such as a data output.')}</div>
{:else if !items.length}
    {#if edit}<div class="rw-note">{t('No items to repeat yet: bind Items to a list, such as a data output.')}</div>{/if}
{:else}
    <div class="rw rw--{direction}" style="gap: {gap}; --rw-columns: {columns}; --rw-narrow-columns: {narrow}" inert={edit && !own}>
        {#each drawn as _, i (i)}
            {#if own}
                <!-- Made again only for another instance holding it: the item is read as it changes. -->
                {@const item = new ItemInstance(inst, c, i, () => items[i])}
                {#snippet body()}
                    {#each kids as k (k.id)}
                        <WidgetNode inst={item} c={k} edit={edit && i === 0} {marked} {onselect} {onmenu} />
                    {/each}
                {/snippet}
                {@render item_of(i, body)}
            {:else}
                {@const child = inst.inner(() => c, widget, { index: i, value: () => items[i] })}
                {#snippet body()}<WidgetView inst={child} />{/snippet}
                {@render item_of(i, body)}
            {/if}
        {/each}
    </div>
    {#if drawn.length < items.length}<div class="rw-end" bind:this={end}></div>{/if}
{/if}

<style>

    .rw {
        display:        flex;
        flex-direction: column;
        min-width:      0;
    }

    .rw--row {
        flex-direction: row;
        flex-wrap:      wrap;
    }

    .rw--grid {
        display:               grid;
        grid-template-columns: repeat(var(--rw-columns), minmax(0, 1fr));
    }

    /* Its Columns on a Phone, as a Grid's (docs/editors/layout-editor/layout.md#a-grid-on-a-phone):
     * the editor's sheet asked as a container, a published page's window by a media query. */
    @container page (width < 600px) {
        .rw--grid { grid-template-columns: repeat(var(--rw-narrow-columns, 1), minmax(0, 1fr)); }
    }
    @media (width < 600px) {
        :global(.pub) .rw--grid { grid-template-columns: repeat(var(--rw-narrow-columns, 1), minmax(0, 1fr)); }
    }

    .rw-item {
        display:   flex;
        min-width: 0;
    }

    .rw--row > .rw-item { flex: 0 1 auto; }

    /* Its own components, laid out as a column's: one under another. */
    .rw-own {
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .rw-end { block-size: 1px; }

    .rw-opens { cursor: pointer; border-radius: var(--radius-sm); }
    .rw-opens:hover { background: var(--colour-state-hover); }
    .rw-opens:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    .rw-note {
        padding:       var(--space-2xs) var(--space-xs);
        border:        var(--border-width-sm) dashed var(--colour-border-default);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-tertiary);
        font-size:     var(--font-size-xs);
    }

</style>
