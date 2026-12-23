<script lang="ts">

    import { getContext, onMount } from 'svelte';
    import type { Snippet }        from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        children?: Snippet;
    }

    let { children }: Props = $props();

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const ctx = getContext<any>('swiper');

    let scroll_el: HTMLDivElement | undefined = $state();

    let start_x      = 0;
    let start_scroll = 0;
    let was_dragging = false;

    const DRAG_THRESHOLD = 5;

    // Measured again as it's resized and as items come and go, so the buttons follow.
    onMount(() => {
        const el = scroll_el;
        if (!el) return;
        ctx.slider_el = el;
        const measure = () => {
            ctx.page_width  = el.clientWidth;
            ctx.total_items = el.firstElementChild?.children.length ?? 0;
        };
        measure();
        const sized = new ResizeObserver(measure);
        sized.observe(el);
        const changed = new MutationObserver(measure);
        if (el.firstElementChild) changed.observe(el.firstElementChild, { childList: true });
        return () => {
            sized.disconnect();
            changed.disconnect();
        };
    });

    $effect(() => {
        if (!scroll_el) return;
        function on_click_capture(e: MouseEvent) {
            if (was_dragging) {
                e.stopPropagation();
                e.preventDefault();
                was_dragging = false;
            }
        }
        scroll_el.addEventListener('click', on_click_capture, true);
        return () => scroll_el?.removeEventListener('click', on_click_capture, true);
    });

    function on_move(x: number) {
        if (!ctx.is_dragging || !scroll_el) return;
        const diff = x - start_x;
        if (Math.abs(diff) > DRAG_THRESHOLD) was_dragging = true;
        const new_scroll = start_scroll - diff;
        scroll_el.scrollLeft = new_scroll;
        // From the start, which is the right when right to left, where scrollLeft is below 0.
        ctx.current_position = Math.abs(scroll_el.scrollLeft);
    }

    function on_mouse_down(e: MouseEvent) {
        was_dragging    = false;
        ctx.is_dragging = true;
        start_x         = e.pageX;
        start_scroll    = scroll_el?.scrollLeft ?? 0;
    }

    function on_mouse_move(e: MouseEvent) { on_move(e.pageX); }
    function on_end()                      { ctx.is_dragging = false; }

    function on_touch_start(e: TouchEvent) {
        was_dragging    = false;
        ctx.is_dragging = true;
        start_x         = e.touches[0].pageX;
        start_scroll    = scroll_el?.scrollLeft ?? 0;
    }

    function on_touch_move(e: TouchEvent) { on_move(e.touches[0].pageX); }

</script>

<div class="sc-outer">
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div
        bind:this={scroll_el}
        class="sc-scroll"
        aria-label={t('Swiper carousel')}
        onmousedown={on_mouse_down}
        onmousemove={on_mouse_move}
        onmouseup={on_end}
        onmouseleave={on_end}
        ontouchstart={on_touch_start}
        ontouchmove={on_touch_move}
        ontouchend={on_end}
    >
        <div
            class="sc-track"
            style="gap: {ctx.eff_space_between}px; --sw-item-w: {ctx.eff_item_width}px"
        >
            {@render children?.()}
        </div>
    </div>
</div>

<style>

    .sc-outer {
        display:     flex;
        align-items: center;
        width:       100%;
    }

    .sc-scroll {
        width:    100%;
        overflow: hidden;
        cursor:   grab;
    }

    .sc-scroll:active { cursor: grabbing; }

    .sc-track {
        display:     flex;
        align-items: center;
    }

    /* Each direct child gets the configured item width */
    .sc-track > :global(*) {
        flex-shrink: 0;
        width:       var(--sw-item-w, 224px);
    }

</style>
