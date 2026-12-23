<script lang="ts">

    import { setContext }  from 'svelte';
    import type { Snippet } from 'svelte';
    import { reduced } from './motion.svelte.ts';

    export interface SwiperSettings {
        item_width?:               number | [number, number];
        space_between?:            number | [number, number];
        hide_navigation_buttons?:  boolean;
    }

    interface Props {
        settings?: SwiperSettings;
        children?: Snippet;
    }

    let { settings = {}, children }: Props = $props();

    const raw_item_width    = $derived(settings.item_width              ?? 224);
    const raw_space_between = $derived(settings.space_between           ?? 24);
    const hide_nav          = $derived(settings.hide_navigation_buttons ?? false);

    let is_mobile = $state(false);
    $effect(() => {
        if (typeof window !== 'undefined') is_mobile = window.innerWidth < 768;
    });

    const eff_item_width = $derived(
        Array.isArray(raw_item_width)
            ? (is_mobile ? raw_item_width[0] : raw_item_width[1])
            : raw_item_width
    );

    const eff_space_between = $derived(
        Array.isArray(raw_space_between)
            ? (is_mobile ? raw_space_between[0] : raw_space_between[1])
            : raw_space_between
    );

    let slider_el:       HTMLElement | null = $state(null);
    let current_position = $state(0);
    let is_dragging      = $state(false);
    let total_items      = $state(0);
    let page_width       = $state(0);

    const item_scroll_width    = $derived(eff_item_width + eff_space_between);
    const max_scroll           = $derived(Math.max(0, total_items * item_scroll_width - page_width));
    const should_hide_next     = $derived(current_position >= max_scroll && !is_dragging);
    const should_hide_prev     = $derived(current_position <= 0 && !is_dragging);
    const should_hide_controls = $derived(total_items * item_scroll_width <= page_width || hide_nav);

    /** A distance from the start as `scrollLeft`, which runs below 0 right to left. */
    const along = (n: number) => (slider_el && getComputedStyle(slider_el).direction === 'rtl' ? -n : n);

    /** Scrolled there smoothly, or at once under Reduce Motion. */
    function to(left: number) {
        slider_el?.scrollTo(reduced() ? { left, behavior: 'instant' } : { left, behavior: 'smooth' });
    }

    function on_next() {
        if (!slider_el) return;
        const next = Math.min(current_position + item_scroll_width, max_scroll);
        current_position = next;
        to(along(next));
    }

    function on_prev() {
        if (!slider_el) return;
        const prev = Math.max(0, current_position - item_scroll_width);
        current_position = prev;
        to(along(prev));
    }

    setContext('swiper', {
        get eff_item_width()            { return eff_item_width; },
        get eff_space_between()         { return eff_space_between; },
        get slider_el()                 { return slider_el; },
        set slider_el(v: HTMLElement | null) { slider_el = v; },
        get current_position()          { return current_position; },
        set current_position(v: number) { current_position = v; },
        get is_dragging()               { return is_dragging; },
        set is_dragging(v: boolean)     { is_dragging = v; },
        get total_items()               { return total_items; },
        set total_items(v: number)      { total_items = v; },
        get page_width()                { return page_width; },
        set page_width(v: number)       { page_width = v; },
        get should_hide_next()          { return should_hide_next; },
        get should_hide_prev()          { return should_hide_prev; },
        get should_hide_controls()      { return should_hide_controls; },
        get item_scroll_width()         { return item_scroll_width; },
        on_next,
        on_prev,
    });

</script>

<div class="swiper-root">
    {@render children?.()}
</div>

<style>

    .swiper-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        width:          100%;
    }

</style>
