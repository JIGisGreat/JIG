<!-- A long list drawn only where it's in view, and a margin past it: the rest is space as tall as
     it would be, from the heights of items drawn so far (their average for those not drawn yet).
     The nearest scrolling container scrolls it, so it can sit in a page with other things. A
     list shorter than `all_below` is drawn whole. -->
<script lang="ts" generics="T">

    import { onMount, type Snippet } from 'svelte';

    interface Props {
        items:      T[];
        key:        (item: T) => string;
        /** One item, and its index in `items`. */
        children:   Snippet<[T, number]>;
        /** An item's height in px before any has been drawn. */
        estimate?:  number;
        /** Lists shorter than this are drawn whole. */
        all_below?: number;
        /** How far past each edge of the view to draw, in px. */
        overscan?:  number;
        /** The items in view, from `first` up to `end`, without the margin drawn past it: told
            as it scrolls, for what's read only while it shows (the Containers' stats). */
        onview?:    (first: number, end: number) => void;
    }

    let {
        items,
        key,
        children,
        estimate  = 28,
        all_below = 150,
        overscan  = 600,
        onview,
    }: Props = $props();

    let el: HTMLDivElement | undefined = $state();
    let scroller: HTMLElement | null = null;

    // Heights of the items drawn so far, by key; `measured` counts changes to them.
    const heights = new Map<string, number>();
    let measured = $state(0);

    // The part of the list in view, in px from its top, once it's been looked at: until then
    // nothing is drawn, or every list of many (a toolbar's sections) drew a screenful at first.
    let view_top    = $state(0);
    let view_bottom = $state(0);
    let looked      = $state(false);

    const whole = $derived(items.length < all_below);

    // Each item's top, and the list's height at the end.
    const tops = $derived.by(() => {
        void measured;
        let sum = 0;
        for (const h of heights.values()) sum += h;
        const guess = heights.size ? sum / heights.size : estimate;
        const out = new Float64Array(items.length + 1);
        for (let i = 0; i < items.length; i++) out[i + 1] = out[i] + (heights.get(key(items[i])) ?? guess);
        return out;
    });

    /** The first item whose bottom is below `y`. */
    function index_at(y: number): number {
        let lo = 0;
        let hi = items.length;
        while (lo < hi) {
            const mid = (lo + hi) >> 1;
            if (tops[mid + 1] <= y) lo = mid + 1;
            else hi = mid;
        }
        return lo;
    }

    const start = $derived(whole ? 0 : index_at(view_top - overscan));
    const end   = $derived(whole ? items.length : !looked ? 0 : Math.min(items.length, index_at(view_bottom + overscan) + 1));
    const shown = $derived(items.slice(start, end));
    const before = $derived(whole ? 0 : tops[start]);
    const after  = $derived(whole ? 0 : tops[items.length] - tops[end]);

    $effect(() => {
        if (!onview || !looked) return;
        onview(index_at(view_top), Math.min(items.length, index_at(view_bottom) + 1));
    });

    /** Where the scroller's view is over the list. */
    function look() {
        if (!el || !scroller) return;
        const s = scroller.getBoundingClientRect();
        const top = s.top - el.getBoundingClientRect().top;
        view_top = top;
        view_bottom = top + s.height;
        looked = true;
    }

    onMount(() => {
        let p = el?.parentElement ?? null;
        while (p && !/(auto|scroll)/.test(getComputedStyle(p).overflowY)) p = p.parentElement;
        scroller = p ?? document.scrollingElement as HTMLElement | null;
        if (!scroller) return;
        const target = scroller === document.scrollingElement ? window : scroller;
        target.addEventListener('scroll', look, { passive: true });
        const resized = new ResizeObserver(look);
        resized.observe(scroller);
        // After the other lists drawn with it have set up, so many in one scroll (a toolbar's
        // sections) read the page's layout once rather than once each between their drawing.
        queueMicrotask(look);
        return () => {
            target.removeEventListener('scroll', look);
            resized.disconnect();
            sizes.disconnect();
            cancelAnimationFrame(relayout);
        };
    });

    // Heights are kept as they're measured, and the list laid out again with them in the next
    // frame: laid out at once, the padding's change resized what holds the list inside the
    // observers' own round, and the browser reported the observers it then couldn't tell
    // ("ResizeObserver loop completed with undelivered notifications"), every time Info grew.
    let relayout = 0;
    const sizes = new ResizeObserver((entries) => {
        let changed = false;
        for (const e of entries) {
            const k = (e.target as HTMLElement).dataset.vlKey;
            const h = e.borderBoxSize[0]?.blockSize ?? (e.target as HTMLElement).offsetHeight;
            if (k !== undefined && heights.get(k) !== h) {
                heights.set(k, h);
                changed = true;
            }
        }
        if (changed && !relayout) relayout = requestAnimationFrame(() => {
            relayout = 0;
            measured++;
        });
    });

    function measure(node: HTMLElement) {
        sizes.observe(node);
        return { destroy: () => sizes.unobserve(node) };
    }

    /** Scroll the item at `index` into view, if it isn't; it's drawn once the view settles. */
    export function reveal(index: number) {
        if (!el || !scroller || index < 0 || index >= items.length) return;
        const s = scroller.getBoundingClientRect();
        const top = el.getBoundingClientRect().top - s.top + scroller.scrollTop + tops[index];
        const bottom = top + tops[index + 1] - tops[index];
        if (top < scroller.scrollTop) scroller.scrollTop = top;
        else if (bottom > scroller.scrollTop + scroller.clientHeight) scroller.scrollTop = bottom - scroller.clientHeight;
        look();
    }

</script>

<div class="vl" bind:this={el} role="none" style:padding-top="{before}px" style:padding-bottom="{after}px">
    {#each shown as item, i (key(item))}
        <div class="vl-item" role="none" data-vl-key={key(item)} use:measure>
            {@render children(item, start + i)}
        </div>
    {/each}
</div>

<style>

    .vl {
        display:        flex;
        flex-direction: column;
    }

    /* Its own block, so an item's margins are inside what's measured. */
    .vl-item { display: flow-root; }

</style>
