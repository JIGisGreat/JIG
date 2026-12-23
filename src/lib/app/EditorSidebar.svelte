<!-- Every editor's sidebar (N), Blender's sidebar region
     (docs/editors/window/toolbar-and-sidebar.md): docked at the right (the left, swapped), resized
     by dragging its inner edge, see-through when it overlaps and over the body of an editor that
     `overlaps`, hidden while it doesn't fit what the toolbar leaves of the area
     (`region-fit.svelte.ts`). Its tabs are a column of icons on its left edge, as Blender's
     Properties editor's: the editor's own, then a group of Docs, the editor's document
     (`DocTab.svelte`, docs/editors/docs.md#the-docs-tab), and Editor Settings, which every editor
     has (docs/editors/window/toolbar-and-sidebar.md#editor-settings), with a header naming the tab
     shown. Editors give their tabs' icons and contents; an editor with none shows Editor Settings
     first. Like the toolbar, it's a direct child of the body's flex row, and on a phone slides in
     over the editor (docs/editors/window/phone.md). -->
<script module lang="ts">

    import { editorSettings, type AreaLeaf } from './layout.svelte.ts';

    /** One of an editor's sidebar tabs: its icon in the column, named by its label. */
    export interface SidebarTab {
        value: string;
        label: string;
        /** An Iconify name, the editor's own where it has one for the same thing. */
        icon:  string;
    }

    /** Show the editor's own tab rather than Docs or Editor Settings (`edit-in-sidebar.ts`). */
    export function showOwnTab(area: AreaLeaf): void {
        const own = area.settings?.[area.type];
        if (!own?.open && !own?.docs) return;
        const set = editorSettings(area);
        set.open = false;
        set.docs = false;
    }

</script>

<script lang="ts">

    import { untrack, type Snippet } from 'svelte';
    import { regionOpened, slidingRegions } from './phone/phone.svelte.ts';
    import { swipeToClose } from './phone/swipe.ts';
    import Button from '#lib/components/Button.svelte';
    import Tabs from '#lib/components/Tabs.svelte';
    import EditorSettingsPanel from './EditorSettingsPanel.svelte';
    import DocTab from '#lib/editors/docs/DocTab.svelte';
    import { EDITORS } from './editors.ts';
    import { keptPx, regionLook, regionsFor, scaledPx } from './interface.svelte.ts';
    import { fits, regionPx, sidebarHidden, sidebarOver, toolbarTaken, watchWidth } from './region-fit.svelte.ts';
    import SidebarHint from './SidebarHint.svelte';
    import { giveSidebarBody } from './sidebar-body.ts';
    import { direction, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { drawnScale } from '#lib/utils/drawn_scale.ts';

    interface Props {
        area:      AreaLeaf;
        /** The editor's own tabs, each an icon named by its label; none for an editor whose
            sidebar is only Docs and its settings. */
        tabs?:     SidebarTab[];
        /** The editor's tab shown (when it has more than one). */
        tab?:      string;
        ontab?:    (tab: string) => void;
        onclose:   () => void;
        /** Width before the user resizes it, in rem. */
        width?:    `${number}rem`;
        /** The editor's tab content. */
        children?: Snippet;
        /** The editor's own settings, above View in Editor Settings. */
        settings?: Snippet;
        /** More of View, under the editor's view options (a dashboard's background). */
        view?:     Snippet;
        /** Offer the area's Background in View; off where the editor draws its own (a dashboard). */
        background?: boolean;
        /** Its name, "Sidebar" unless an editor's would be taken for another's (a canvas's). */
        label?:    string;
    }

    let { area, tabs = [], tab, ontab, onclose, width = '19rem', children, settings, view, background = true, label }: Props = $props();

    // On a phone: over the editor, the only region shown; docked in an area widget, as on a desktop.
    const sliding = slidingRegions();
    const phone = $derived(sliding());
    $effect(() => {
        const close = onclose;
        if (phone) return untrack(() => regionOpened(close));
    });

    const SETTINGS = '__settings';
    /** The sidebar's width, as drawn. */
    let measured = $state(0);
    const DOCS = '__docs';
    let body = $state<HTMLDivElement>();
    giveSidebarBody(() => body ?? null);

    // Read without making anything: the area's settings are made when first changed.
    const own = $derived(area.settings?.[area.type]);
    const regions = $derived(regionsFor(area));
    const under = $derived(regions.overlap && !!EDITORS[area.type].overlaps);
    const showing = $derived(own?.open ? SETTINGS : own?.docs ? DOCS : (tab ?? tabs[0]?.value ?? SETTINGS));
    // The editor's tabs, then Docs and Editor Settings as a group of their own, every one its icon
    // alone, its label its tooltip and its name.
    const items = $derived([
        ...tabs.map((x) => ({ ...x, icon_only: true })),
        { value: DOCS, label: t('Docs'), icon: 'lucide:book-open', icon_only: true, group: tabs.length > 0 },
        { value: SETTINGS, label: t('Editor Settings'), icon: 'lucide:settings-2', icon_only: true }
    ]);
    const heading = $derived(items.find((x) => x.value === showing)?.label ?? '');
    const ids = $derived(`esb-${area.id}`);

    function choose(value: string) {
        const set = editorSettings(area);
        set.open = value === SETTINGS;
        set.docs = value === DOCS;
        if (value !== SETTINGS) ontab?.(value);
    }

    // ── Resizing ─────────────────────────────────────────────────────────────

    let root = $state<HTMLElement>();

    // Shown while it fits what the toolbar leaves of the row (the area's width).
    let row_width = $state(0);
    $effect(() => {
        const row = root?.parentElement;
        if (row) return watchWidth(row, (w) => (row_width = w));
    });
    const fitting = $derived(phone || fits(regionPx(own?.sidebar_width, width), row_width && row_width - (toolbarTaken[area.id] ?? 0)));
    // Too wide for the area, it's hidden, leaving a hint; shown all the same, it's over the body.
    const over = $derived(!fitting && !!sidebarOver[area.id]);
    const shown = $derived(fitting || over);
    $effect(() => {
        const id = area.id;
        sidebarHidden[id] = !shown;
        return () => delete sidebarHidden[id];
    });
    // Closed (unmounted) or fitting again, it's hidden for size again next time.
    $effect(() => {
        const id = area.id;
        if (fitting) delete sidebarOver[id];
        return () => delete sidebarOver[id];
    });

    /** Shown over the body while it doesn't fit (its hint, or N). */
    function showOver(): void {
        sidebarOver[area.id] = true;
    }


    // Over the body, it tells its row how much of the body it covers, so what floats at the body's
    // edges moves clear of it: `--region-inset-left` / `-right`. It's at the end of the row, the
    // left under a language written right to left, unless swapped.
    const atLeft = $derived(regions.swapped !== (direction() === 'rtl'));
    $effect(() => {
        const row = root?.parentElement;
        if (!row || !(under || over) || !shown || phone) return;
        const prop = `--region-inset-${atLeft ? 'left' : 'right'}`;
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
        drag = { x: e.clientX, w: root.offsetWidth, max: Math.max(220, parent * 0.75), s: drawnScale(root) };
    }

    function move(e: PointerEvent) {
        if (!drag) return;
        const by = ((drag.x - e.clientX) / drag.s) * (atLeft ? -1 : 1);
        editorSettings(area).sidebar_width = keptPx(Math.min(drag.max, Math.max(200, drag.w + by)));
    }

    function up() {
        drag = null;
    }

</script>

{#if !shown && !phone}
    <SidebarHint {area} swapped={regions.swapped} {atLeft} onshow={showOver} />
{/if}
<div
    class="esb nowheel"
    class:is-swapped={regions.swapped}
    class:is-overlap={regions.overlap}
    class:is-under={under || over}
    class:is-over={over}
    class:is-too-small={!shown}
    class:is-phone={phone}
    class:is-from-left={atLeft}
    bind:this={root}
    bind:clientWidth={measured}
    role="complementary"
    aria-label={label ?? t('Sidebar')}
    style="--esb-width: {own?.sidebar_width ? `${scaledPx(own.sidebar_width)}px` : width}; {regionLook(area)}"
    {@attach phone ? swipeToClose(atLeft ? 'left' : 'right', onclose) : undefined}
>
    {#if !phone}
    <div
        class="esb-edge"
        role="separator"
        aria-orientation="vertical"
        aria-label={t('Resize the sidebar')}
        data-tooltip={tip('Drag to resize; double-click for the usual width')}
        onpointerdown={down}
        onpointermove={move}
        onpointerup={up}
        onpointercancel={up}
        ondblclick={() => delete editorSettings(area).sidebar_width}
    ></div>
    {/if}
    <div class="esb-pane">
        <div class="esb-head">
            <div class="esb-title">{heading}</div>
            <Button variant="ghost" size="sm" icon="lucide:x" aria_label={t('Close sidebar (N)')} tooltip={tip('Close (N)')} onclick={onclose} />
        </div>
        <div class="esb-body" role="tabpanel" id="{ids}-panel" aria-labelledby="{ids}-{showing}" bind:this={body}>
            {#if showing === SETTINGS}
                <EditorSettingsPanel {area} {settings} {view} {background} />
            {:else if showing === DOCS}
                <DocTab {area} />
            {:else}
                {@render children?.()}
            {/if}
        </div>
    </div>
    <div class="esb-rail">
        <Tabs {items} value={showing} onchange={choose} vertical id_prefix={ids} aria_label={t('Sidebar tabs')} />
    </div>
</div>

<style>

    /* The frame doesn't scroll, so the edge, the header and the tabs stay put; the body does. */
    .esb {
        position:       relative;
        display:        flex;
        flex-shrink:    0;
        box-sizing:     border-box;
        width:          var(--esb-width);
        min-width:      0;
        background:     var(--colour-bg-surface);
        border-inline-start:    var(--border-width-sm) solid var(--colour-border-default);
        font-size:      var(--font-size-xs);
        /* A compact picker's label and value wrap onto two lines when they don't fit one,
           rather than both being cut (`PickerTrigger`). */
        --compact-wrap: wrap;
    }

    /* Swapped: before the editor's body, its edge on the right. */
    .esb.is-swapped {
        order:        -1;
        border-inline-start:  none;
        border-inline-end: var(--border-width-sm) solid var(--colour-border-default);
    }

    .esb.is-too-small { display: none; }

    /* A wrapped label has its own line, so it may take all of it. */
    .esb :global(.pt.is-compact .compact-label) { max-width: 100%; }

    /* Shown though it doesn't fit: over the body, as an overlapping one is, with a shadow. */
    .esb.is-over { box-shadow: var(--shadow-md); }

    /* Overlapping: as the toolbar (`EditorToolbar.svelte`). */
    .esb.is-overlap {
        background:      color-mix(in srgb, var(--colour-bg-surface) var(--region-opacity), transparent);
        backdrop-filter: blur(var(--region-blur));
    }

    .esb.is-under {
        z-index:             var(--z-raised);
        margin-inline-start: calc(-1 * var(--esb-width));
    }

    .esb.is-under.is-swapped {
        margin-inline-start: 0;
        margin-inline-end:   calc(-1 * var(--esb-width));
    }

    .esb-edge {
        position: absolute;
        top:      0;
        bottom:   0;
        inset-inline-start:     -3px;
        width:    6px;
        z-index:  var(--z-raised);
        cursor:   col-resize;
    }

    .is-swapped > .esb-edge {
        inset-inline-start:  auto;
        inset-inline-end: -3px;
    }

    .esb-edge:hover { background: color-mix(in srgb, var(--colour-primary) 35%, transparent); }

    /* The pane: the header naming the tab shown, over its body. */
    .esb-pane {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .esb-head {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-xs);
        padding:         var(--space-sm) var(--space-sm) 0;
    }

    /* A long title (in another language) goes on a second line rather than being cut. */
    .esb-title {
        min-width:     0;
        overflow-wrap: anywhere;
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-primary);
    }

    /* The tabs, a column on the sidebar's left edge (its start, under a language written right
       to left), as Blender's Properties editor's, whichever side the sidebar is docked on. */
    .esb-rail {
        order:             -1;
        flex-shrink:       0;
        overflow-y:        auto;
        scrollbar-width:   none;
        padding:           var(--space-sm) var(--space-2xs);
        border-inline-end: var(--border-width-sm) solid var(--colour-border-default);
    }

    .esb-body {
        display:        flex;
        flex-direction: column;
        flex:           1;
        gap:            var(--space-sm);
        min-height:     0;
        min-width:      0;
        overflow-y:     auto;
        --esb-pad:      var(--space-sm);
        padding:        var(--esb-pad);
    }

    /* On a phone: the whole screen above the tab bar, slid in from its edge (`window.css`). */
    .esb.is-phone {
        position:   fixed;
        /* The window's height, which the keyboard shortens (`phone/keyboard.ts`), less the tab bar. */
        inset:      var(--phone-top, 0px) 0 auto 0;
        height:     calc(var(--phone-height, 100dvh) - var(--phone-tab-bar-height, 0px));
        z-index:    var(--z-overlay);
        width:      auto;
        margin:     0;
        border:     none;
        font-size:  inherit;
        animation:  phone-slide-from-right var(--duration-normal) var(--ease-out);
        transition: translate var(--duration-normal) var(--ease-out);
    }

    .esb.is-phone.is-from-left { animation-name: phone-slide-from-left; }

    :global(:root[data-motion='reduce']) .esb.is-phone { animation: none; transition: none; }

    .esb.is-phone .esb-head {
        height:           var(--window-header-height);
        padding-block:    0;
        padding-inline:   var(--space-sm) var(--space-2xs);
        border-block-end: var(--border-width-sm) solid var(--colour-border-default);
    }

    /* Big enough to tap, as a phone's other controls. */
    .esb.is-phone .esb-rail :global(.tab-trigger) {
        width:  2.5rem;
        height: 2.5rem;
    }

    /* For editors to say there's nothing to show. */
    .esb-body :global(.esb-empty) { color: var(--colour-text-tertiary); }

</style>
