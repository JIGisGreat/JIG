<!-- A pie's ring as it's drawn (docs/library/themes.md#controls, the Pie Menus kind): a wedge for
     each item in Blender's order round a hollow centre, each with its icon, its name under it
     (cut short to fit its wedge, on up to two lines with `wrap`) and its number pad key, the one pointed at in Inner Selected;
     the slots no item fills are ghosts, the wedge's shape at part strength, there only to show
     the ring. With `pickable` every slot, ghost or filled, is a button (Tab goes round clockwise
     from the top, a click or Enter picks it) lit while pointed at, focused or `active`, named by
     `slot_label`: Preferences' Quick Menu sets its wedges so; there a name cut short is shown
     whole in the centre while its slot is pointed at or focused. Mostly drawing: `PieMenu` gives it the
     pointer, and the Theme Editor's gallery and Preferences' quick menu a still one, where a
     null item leaves its slot a ghost. Its layout is `pie-menu.ts`. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import Icon from './Icon.svelte';
    import { centreName, PIE_CLOCKWISE, PIE_NUMBERS, PIE_SLOTS, rowWidth, slotPoint, wedgePath } from './pie-menu.ts';
    import type { PopupMenuItem } from './popup-menu.ts';

    interface Props {
        /** In slot order; a null leaves its slot empty. */
        items:    (PopupMenuItem | null)[];
        /** The slot pointed at, or -1. */
        active?:  number;
        /** Its outer radius, in rem. */
        radius?:  number;
        /** Slices are clicked (`PieMenu`), rather than only drawn. */
        onpick?:  (i: number) => void;
        /** What's in the hollow centre. */
        centre?:  Snippet;
        /** Names on up to two lines before they're cut short (a still preview's, where nothing
            else says them). */
        wrap?:    boolean;
        /** Every slot is a button that `onpick` hears, ghosts too, `active` the one picked now. */
        pickable?: boolean;
        /** A slot's name for a screen reader when `pickable` (its item's label by default). */
        slot_label?: (i: number) => string;
    }

    let {
        items,
        active = -1,
        radius = 10,
        onpick,
        centre,
        wrap = false,
        pickable = false,
        slot_label,
    }: Props = $props();

    /** The root's font size, which every rem is. */
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    const outer = $derived(radius * rem);
    const inner = $derived(outer * 0.42);
    // Each edge's inset, so the rounding stroke (at most twice this, less a gap) fits.
    const inset = $derived(0.45 * rem);
    const shown = $derived(items.slice(0, PIE_SLOTS));
    const ghosts = $derived(Array.from({ length: PIE_SLOTS }, (_, i) => i).filter((i) => !shown[i]));
    // Each slot's centre, and how wide its name can be inside the wedge where it's drawn: the row
    // under the icon, or without one the row the icon's room lets it rise to, about the centre.
    /** The slot under the pointer or holding focus, lit like the active one when `pickable`. */
    let hover = $state(-1);
    let focus = $state(-1);
    /** Focus lights a slot only when the keyboard moved it: after a click, focus coming back
        from a dialog the slot opened would otherwise leave it lit. */
    let by_keys = $state(false);
    const lit = (i: number) => i === active || (pickable && (i === hover || (by_keys && i === focus)));
    /** Each slot's name as drawn, to tell whether it's cut short. */
    const label_els: (HTMLDivElement | undefined)[] = $state([]);
    /** The name of the slot pointed at or focused, when its wedge cuts it short: whole in the
        centre. The pie menu names its slice there itself. */
    const whole = $derived.by(() => {
        const i = !pickable ? -1 : hover >= 0 ? hover : by_keys ? focus : -1;
        const el = i >= 0 ? label_els[i] : undefined;
        return el && (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) ? centreName(shown[i]?.label ?? '') : undefined;
    });
    // Pickable slots are tabbed round clockwise from the top; a menu's keep slot order.
    const order = $derived(pickable ? [...PIE_CLOCKWISE] : Array.from({ length: PIE_SLOTS }, (_, i) => i));
    const slots = $derived(Array.from({ length: PIE_SLOTS }, (_, i) => {
        const p = slotPoint(i, (inner + outer) / 2);
        const width = (top: number, bottom: number) => rowWidth(i, p.x, p.y + top * rem, p.y + bottom * rem, inner, outer, inset);
        // A name on two lines moves what's over it up half a line, as the slice is centred.
        return wrap ? { ...p, label: width(0.3, 1.9), bare: width(-0.8, 0.8) } : { ...p, label: width(0.6, 1.4), bare: width(0, 0.8) };
    }));

</script>

<svelte:window onpointerdowncapture={() => (by_keys = false)} onkeydowncapture={() => (by_keys = true)} />

<div class="pie-ring" style:--pie-r="{outer}px" style:--pie-inner="{inner}px">
    <svg class="pie-svg" viewBox="{-outer} {-outer} {2 * outer} {2 * outer}" aria-hidden="true">
        {#each shown as item, i (i)}
            {#if item}
                {@const d = wedgePath(i, inner, outer, inset)}
                <path class="pie-edge" {d} />
                <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions (the slot's button has the keys) -->
                <path class="pie-wedge" class:is-active={lit(i)} class:is-pickable={pickable} {d}
                    onpointerenter={pickable ? () => (hover = i) : undefined}
                    onpointerleave={pickable ? () => (hover = -1) : undefined}
                    onclick={pickable ? () => onpick?.(i) : undefined} />
            {/if}
        {/each}
        {#each ghosts as i (i)}
            {@const d = wedgePath(i, inner, outer, inset)}
            <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions (the slot's button has the keys) -->
            <g class="pie-ghost"><path class="pie-edge" {d} /><path class="pie-wedge" class:is-active={lit(i)} class:is-pickable={pickable} {d}
                onpointerenter={pickable ? () => (hover = i) : undefined}
                onpointerleave={pickable ? () => (hover = -1) : undefined}
                onclick={pickable ? () => onpick?.(i) : undefined} /></g>
        {/each}
    </svg>
    {#each order as i (i)}
        {@const item = shown[i]}
        {#if item || pickable}
        {@const p = slots[i]}
        <button
            type="button"
            role={pickable ? 'button' : 'menuitem'}
            class="pie-slice"
            class:is-active={lit(i)}
            class:is-empty={!item}
            tabindex={pickable ? 0 : -1}
            disabled={item?.disabled}
            aria-label={slot_label?.(i) ?? item?.label}
            aria-keyshortcuts={String(PIE_NUMBERS[i])}
            style:left="{outer + p.x}px"
            style:top="{outer + p.y}px"
            onpointerenter={pickable ? () => (hover = i) : undefined}
            onpointerleave={pickable ? () => (hover = -1) : undefined}
            onfocus={pickable ? () => (focus = i) : undefined}
            onblur={pickable ? () => (focus === i && (focus = -1)) : undefined}
            onclick={(e) => { e.stopPropagation(); onpick?.(i); }}
        >
            <div class="pie-number" aria-hidden="true">{PIE_NUMBERS[i]}</div>
            {#if item}
                {#if item.icon}<Icon icon={item.icon} size="1.25rem" colour="currentColor" />{/if}
                <div class="pie-label" class:is-wrapped={wrap} bind:this={label_els[i]} style:max-width="{item.icon ? p.label : p.bare}px" aria-hidden="true">{item.label}</div>
            {:else}
                <Icon icon="lucide:plus" size="1rem" colour="currentColor" />
            {/if}
        </button>
        {/if}
    {/each}
    {#if whole}<div class="pie-centre"><div class="pie-name">{whole}</div></div>
    {:else if centre}<div class="pie-centre">{@render centre()}</div>{/if}
</div>

<style>

    .pie-ring {
        position:    relative;
        width:       calc(var(--pie-r) * 2);
        height:      calc(var(--pie-r) * 2);
        font-family: var(--font-family-body);
    }

    .pie-svg {
        position: absolute;
        inset:    0;
        width:    100%;
        height:   100%;
        overflow: visible;
        filter:   drop-shadow(0 0.25rem 0.5rem var(--colour-bg-shadow));
    }

    /* A stroke as wide as its corner's rounding, the wedge's own colour, rounds it; its edge
       is the same a hairline wider in Outline under it. */
    .pie-wedge, .pie-edge {
        stroke-linejoin: round;
        stroke-width:    min(calc(var(--radius-lg) * var(--pie-roundness)), 0.7rem);
    }

    .pie-edge {
        fill:         var(--colour-pie-outline);
        stroke:       var(--colour-pie-outline);
        stroke-width: calc(min(calc(var(--radius-lg) * var(--pie-roundness)), 0.7rem) + 2px);
    }

    .pie-wedge {
        fill:       var(--colour-pie-inner);
        stroke:     var(--colour-pie-inner);
        transition: fill var(--duration-fast), stroke var(--duration-fast);
    }

    .pie-wedge.is-pickable { cursor: pointer; }

    .pie-wedge.is-active {
        fill:   var(--colour-pie-inner-selected);
        stroke: var(--colour-pie-inner-selected);
    }

    /* An empty slot: the wedge with its outline, the pair at part strength so it reads as empty
       over a busy canvas in either theme, and nothing to point at. */
    .pie-ghost { opacity: 0.6; }

    :global(:root[data-motion='reduce']) .pie-wedge { transition: none; }

    .pie-slice {
        all:             unset;
        position:        absolute;
        transform:       translate(-50%, -50%);
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        gap:             var(--space-3xs);
        width:           calc(var(--pie-r) * 0.5);
        color:           var(--colour-pie-text);
        cursor:          pointer;
    }

    .pie-slice :global(svg) { color: var(--colour-pie-item); }
    .pie-slice.is-active, .pie-slice.is-active :global(svg) { color: var(--colour-pie-text-selected); }
    .pie-slice:disabled { opacity: 0.5; cursor: default; }
    .pie-slice:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .pie-slice.is-empty { opacity: 0.7; }

    .pie-label {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-size:     var(--font-size-2xs);
        line-height:   1.2;
    }

    .pie-label.is-wrapped {
        display:            -webkit-box;
        -webkit-box-orient: vertical;
        -webkit-line-clamp: 2;
        line-clamp:         2;
        white-space:        normal;
        text-align:         center;
        overflow-wrap:      anywhere;
    }

    .pie-number {
        font-size:   var(--font-size-2xs);
        font-weight: var(--font-weight-semibold);
        line-height: 1;
        opacity:     0.6;
    }

    .pie-centre {
        position:        absolute;
        left:            50%; /* physical: the ring's centre */
        top:             50%;
        transform:       translate(-50%, -50%);
        display:         flex;
        justify-content: center;
        width:           calc(var(--pie-inner) * 2 - 0.5rem);
        pointer-events:  none;
    }

    /* A name in the hollow centre, in the wedges' colours rather than a tooltip's, as the pie's
       own: the slot's whole, or the pie menu's (its slice's, or its title). */
    .pie-centre :global(.pie-name) {
        padding:       var(--space-3xs) var(--space-xs);
        border:        1px solid var(--colour-pie-outline);
        border-radius: calc(var(--radius-lg) * var(--pie-roundness));
        background:    var(--colour-pie-inner);
        color:         var(--colour-pie-text);
        box-shadow:    0 0.125rem 0.375rem var(--colour-bg-shadow);
        font-size:     var(--font-size-sm);
        line-height:   1.25;
        text-align:    center;
        overflow-wrap: anywhere;
    }

</style>
