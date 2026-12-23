<!-- Every editor's toolbar or list (T), Blender's toolbar region
     (docs/editors/window/toolbar-and-sidebar.md): docked at the left (the right, swapped) and
     resized by dragging its inner edge, the width kept with the area; see-through when it overlaps,
     and over the body of an editor that `overlaps`; hidden while the area is too small for it
     (`region-fit.svelte.ts`). On a phone it slides in over the editor with a header and Close, one
     region at a time, closed by a swipe too (docs/editors/window/phone.md); only one given
     `onclose` does, so none covers the screen with no way out, and one without stays docked.
     Editors give what's in it, and keep it a direct child of their body's flex row, where swapping
     is CSS `order`. -->
<script lang="ts">

    import { untrack, type Snippet } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import { regionOpened, slidingRegions } from './phone/phone.svelte.ts';
    import { swipeToClose } from './phone/swipe.ts';
    import { EDITORS } from './editors.ts';
    import { keptPx, regionLook, regionsFor, scaledPx } from './interface.svelte.ts';
    import { editorSettings, type AreaLeaf } from './layout.svelte.ts';
    import { fits, regionPx, toolbarTaken, watchWidth } from './region-fit.svelte.ts';
    import { direction, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { drawnScale } from '#lib/utils/drawn_scale.ts';

    interface Props {
        area:     AreaLeaf;
        /** Width before the user resizes it, in rem. */
        width?:   `${number}rem`;
        label?:   string;
        /** Closing it (T): on a phone, its Close and swipe, without which it doesn't slide in. */
        onclose?: () => void;
        children: Snippet;
    }

    let { area, width = '14rem', label, onclose, children }: Props = $props();

    // On a phone: over the editor, the only region shown, while it can be closed; docked in an
    // area widget, as on a desktop.
    const sliding = slidingRegions();
    const phone = $derived(sliding() && !!onclose);
    $effect(() => {
        const close = onclose;
        if (phone && close) return untrack(() => regionOpened(close));
    });

    const own = $derived(area.settings?.[area.type]?.toolbar_width);
    const shown_width = $derived(own ? `${scaledPx(own)}px` : width);
    const regions = $derived(regionsFor(area));
    const under = $derived(regions.overlap && !!EDITORS[area.type].overlaps);

    let root = $state<HTMLElement>();

    // Shown while it fits the row (the area's width), and taking that much from the sidebar's room.
    let row_width = $state(0);
    $effect(() => {
        const row = root?.parentElement;
        if (row) return watchWidth(row, (w) => (row_width = w));
    });
    const px = $derived(regionPx(own, width));
    const shown = $derived(phone || fits(px, row_width));
    $effect(() => {
        const id = area.id;
        toolbarTaken[id] = shown && !phone ? px : 0;
        return () => delete toolbarTaken[id];
    });

    // Over the body, it tells its row how much of the body it covers, so what floats at the body's
    // edges (the canvas's zoom buttons) moves clear of it: `--region-inset-left` / `-right`. It's
    // at the start of the row, the right under a language written right to left, unless swapped.
    const atRight = $derived(regions.swapped !== (direction() === 'rtl'));
    let measured = $state(0);
    $effect(() => {
        const row = root?.parentElement;
        if (!row || !under || !shown || phone) return;
        const prop = `--region-inset-${atRight ? 'right' : 'left'}`;
        row.style.setProperty(prop, `${measured}px`);
        return () => row.style.removeProperty(prop);
    });

    let drag: { x: number; w: number; max: number; s: number } | null = null;

    function down(e: PointerEvent) {
        if (e.button !== 0 || !root) return;
        e.preventDefault();
        (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        // Laid-out sizes, and the pointer's movement in them, as a canvas window draws it scaled.
        const parent = root.parentElement?.offsetWidth ?? 1000;
        drag = { x: e.clientX, w: root.offsetWidth, max: Math.max(200, parent * 0.6), s: drawnScale(root) };
    }

    function move(e: PointerEvent) {
        if (!drag) return;
        const by = ((e.clientX - drag.x) / drag.s) * (atRight ? -1 : 1);
        editorSettings(area).toolbar_width = keptPx(Math.min(drag.max, Math.max(140, drag.w + by)));
    }

</script>

<div
    class="etb nowheel"
    class:is-swapped={regions.swapped}
    class:is-overlap={regions.overlap}
    class:is-under={under}
    class:is-too-small={!shown}
    class:is-phone={phone}
    class:is-from-right={atRight}
    bind:this={root}
    bind:clientWidth={measured}
    role="complementary"
    aria-label={label ?? t('Toolbar')}
    style="--etb-width: {shown_width}; {regionLook(area)}"
    {@attach phone && onclose ? swipeToClose(atRight ? 'right' : 'left', onclose) : undefined}
>
    {#if phone}
        <div class="etb-head">
            <div class="etb-title">{label ?? t('Toolbar')}</div>
            {#if onclose}<Button variant="ghost" size="sm" icon="lucide:x" aria_label={t('Close')} tooltip={tip('Close (T)')} onclick={onclose} />{/if}
        </div>
    {/if}
    {@render children()}
    {#if !phone}
    <div
        class="etb-edge"
        role="separator"
        aria-orientation="vertical"
        aria-label={t('Resize')}
        data-tooltip={tip('Drag to resize; double-click for the usual width')}
        onpointerdown={down}
        onpointermove={move}
        onpointerup={() => (drag = null)}
        onpointercancel={() => (drag = null)}
        ondblclick={() => delete editorSettings(area).toolbar_width}
    ></div>
    {/if}
</div>

<style>

    .etb {
        position:       relative;
        display:        flex;
        flex-direction: column;
        flex-shrink:    0;
        box-sizing:     border-box;
        width:          var(--etb-width);
        min-width:      0;
        min-height:     0;
        background:     var(--colour-bg-surface);
        border-inline-end:   var(--border-width-sm) solid var(--colour-border-default);
        font-size:      var(--font-size-xs);
    }

    /* Swapped: after the editor's body, its edge on the left. */
    .etb.is-swapped {
        order:        1;
        border-inline-end: none;
        border-inline-start:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .etb.is-too-small { display: none; }

    /* Overlapping: see-through, what's behind it blurred (Preferences › Interface's Opacity and
       Blur). In an editor that `overlaps` it also takes no room, so the body runs under it. */
    .etb.is-overlap {
        background:      color-mix(in srgb, var(--colour-bg-surface) var(--region-opacity), transparent);
        backdrop-filter: blur(var(--region-blur));
    }

    .etb.is-under {
        z-index:           var(--z-raised);
        margin-inline-end: calc(-1 * var(--etb-width));
    }

    .etb.is-under.is-swapped {
        margin-inline-end:   0;
        margin-inline-start: calc(-1 * var(--etb-width));
    }

    /* What the editor puts in fills it. */
    .etb > :global(:not(.etb-edge):not(.etb-head)) {
        flex:       1;
        min-height: 0;
        width:      auto;
    }

    .etb-edge {
        position: absolute;
        top:      0;
        bottom:   0;
        inset-inline-end:    -3px;
        width:    6px;
        z-index:  var(--z-raised);
        cursor:   col-resize;
    }

    .is-swapped > .etb-edge {
        inset-inline-end: auto;
        inset-inline-start:  -3px;
    }

    .etb-edge:hover { background: color-mix(in srgb, var(--colour-primary) 35%, transparent); }

    /* On a phone: the whole screen above the tab bar, slid in from its edge (`window.css`). */
    .etb.is-phone {
        position:   fixed;
        /* The window's height, which the keyboard shortens (`phone/keyboard.ts`), less the tab bar. */
        inset:      var(--phone-top, 0px) 0 auto 0;
        height:     calc(var(--phone-height, 100dvh) - var(--phone-tab-bar-height, 0px));
        z-index:    var(--z-overlay);
        width:      auto;
        margin:     0;
        border:     none;
        font-size:  inherit;
        animation:  phone-slide-from-left var(--duration-normal) var(--ease-out);
        transition: translate var(--duration-normal) var(--ease-out);
    }

    .etb.is-phone.is-from-right { animation-name: phone-slide-from-right; }

    :global(:root[data-motion='reduce']) .etb.is-phone { animation: none; transition: none; }

    .etb-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        height:      var(--window-header-height);
        padding-inline: var(--space-sm) var(--space-2xs);
        border-block-end: var(--border-width-sm) solid var(--colour-border-default);
        flex-shrink: 0;
    }

    .etb-title {
        flex:        1;
        font-size:   var(--font-size-md);
        min-width:   0;
        font-weight: var(--font-weight-semibold);
        overflow:    hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

</style>
