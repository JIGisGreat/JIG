<!-- One node of a workspace's area tree: an area, or two parts with a divider between
     them that resizes them when dragged, or with the arrow keys once Tab has reached it
     (docs/editors/window/workspaces.md#areas). -->
<script lang="ts">

    import AreaTree from './AreaTree.svelte';
    import Area from './Area.svelte';
    import { resizeSplit, type AreaTree as Tree } from './layout.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { remPx } from '#lib/utils/rem.ts';

    interface Props {
        node: Tree;
    }

    let { node }: Props = $props();

    /** Smallest size of either part, in rem: room for a header's first buttons, and for a word
        of a message without breaking it. */
    const MIN_REM = 6;

    /** How far an arrow key moves the divider, of the two parts' size; with Shift, less. */
    const STEP = 0.05, FINE = 0.01;

    let el: HTMLDivElement | undefined = $state();
    let dragging = $state(false);

    function down(e: PointerEvent) {
        if (e.button !== 0) return;
        dragging = true;
        (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        e.preventDefault();
    }

    function move(e: PointerEvent) {
        if (!dragging || !el || node.kind !== 'split') return;
        const r = el.getBoundingClientRect();
        const row = node.dir === 'row';
        const size = row ? r.width : r.height;
        const at = (row ? e.clientX - r.left : e.clientY - r.top);
        resizeSplit(node.id, kept(at / size, size));
    }

    /** A ratio kept so neither part is smaller than the least (or half the size, when it's
        smaller than two). */
    function kept(ratio: number, size: number): number {
        const least = Math.min(MIN_REM * remPx(), size / 2) / size;
        return Math.min(1 - least, Math.max(least, ratio));
    }

    /** The arrow keys along the divider's direction move it, Home and End as far as it goes. The
        key is the divider's alone, not the area's under the pointer. */
    function key(e: KeyboardEvent) {
        if (!el || node.kind !== 'split' || e.ctrlKey || e.altKey || e.metaKey) return;
        const row = node.dir === 'row';
        const by = e.shiftKey ? FINE : STEP;
        const r = el.getBoundingClientRect(), size = row ? r.width : r.height;
        const less = row ? 'ArrowLeft' : 'ArrowUp', more = row ? 'ArrowRight' : 'ArrowDown';
        const to = e.key === less ? node.ratio - by : e.key === more ? node.ratio + by : e.key === 'Home' ? 0 : e.key === 'End' ? 1 : null;
        if (to === null) return;
        e.preventDefault();
        e.stopPropagation();
        resizeSplit(node.id, kept(to, size));
    }

    function up(e: PointerEvent) {
        dragging = false;
        (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
    }

</script>

{#if node.kind === 'area'}
    <Area area={node} />
{:else}
    <div class="at at--{node.dir}" class:at--dragging={dragging} dir="ltr" bind:this={el}>
        <div class="at-part" style="flex: {node.ratio} 1 0">
            <AreaTree node={node.a} />
        </div>
        <!-- A focusable separator is a widget, as a splitter is (WAI-ARIA's Window Splitter). -->
        <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
        <div
            class="at-divider"
            role="separator"
            aria-orientation={node.dir === 'row' ? 'vertical' : 'horizontal'}
            aria-label={node.dir === 'row' ? t('Resize the areas on either side') : t('Resize the areas above and below')}
            aria-valuenow={Math.round(node.ratio * 100)}
            aria-valuemin={0}
            aria-valuemax={100}
            tabindex="0"
            data-tooltip={tip('Drag to resize, or Tab to it and use the arrow keys')}
            onkeydown={key}
            onpointerdown={down}
            onpointermove={move}
            onpointerup={up}
        ></div>
        <div class="at-part" style="flex: {1 - node.ratio} 1 0">
            <AreaTree node={node.b} />
        </div>
    </div>
{/if}

<style>

    .at {
        display:    flex;
        width:      100%;
        height:     100%;
        min-width:  0;
        min-height: 0;
    }

    .at--row    { flex-direction: row; }
    .at--column { flex-direction: column; }

    .at-part {
        position:   relative;
        display:    flex;
        min-width:  0;
        min-height: 0;
        overflow:   hidden;
    }

    .at-divider {
        flex:       0 0 var(--window-gap);
        background: var(--window-gap-bg);
        transition: background var(--duration-fast) var(--ease-out);
    }

    .at--row    > .at-divider { cursor: col-resize; }
    .at--column > .at-divider { cursor: row-resize; }

    .at-divider:hover,
    .at-divider:focus-visible,
    .at--dragging > .at-divider { background: var(--colour-primary); }

    .at-divider:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    /* Keep canvases from taking the pointer while a divider is dragged. */
    .at--dragging { user-select: none; }
    .at--dragging .at-part { pointer-events: none; }

</style>
