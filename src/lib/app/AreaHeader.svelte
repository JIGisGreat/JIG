<!-- An area's header (Blender's): the editor-type menu, then the editor's own menus on the
     left, what it shows and what acts on it in the middle, and its other actions on the right.
     Right-click it for the area options: the header's own (Show Header, Show Menus, Flip), split,
     maximize, close. Too narrow for what it holds, it scrolls, as Blender's does: the wheel or a
     middle-drag anywhere, or a drag on its empty space.
     Hidden, it leaves a small tab that shows it again
     (docs/editors/window/area-header.md#header-options). -->
<script lang="ts">

    import { sideScroll } from '#lib/utils/side_scroll.ts';
    import type { Snippet } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import PopupMenu from '#lib/components/PopupMenu.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import EditorTypeMenu from './EditorTypeMenu.svelte';
    import { EDITORS } from './editors.ts';
    import { areaMenu } from './area-menu.ts';
    import { editorSettings, headerShown, isApart, isHomeArea, isWidgetArea, type AreaLeaf } from './layout.svelte.ts';
    import { setAreaMenus, type HeaderMenu } from './context-menu.svelte.ts';
    import { isFullScreen } from './full-screen.svelte.ts';
    import { goBack, popup } from './open-editor.svelte.ts';
    import { writeState } from './saving.svelte.ts';
    import { undoItems } from './undo-items.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';
    import { line_start } from '#lib/utils/popup_style.ts';
    import { withQuickItems } from './quick-items.ts';

    interface Props {
        area:    AreaLeaf;
        /** The editor's menus (View, Select, …): buttons here, and what right-clicking the area
            offers when nothing more specific is under the pointer. */
        menus?:  () => HeaderMenu[];
        left?:   Snippet;
        /** What it shows and what acts on it (a `DataBlockSelector`), or its search: alone in the
            middle, so it stays centred on the whole header. */
        centre?: Snippet;
        right?:  Snippet;
        /** Not an area of the layout (the File Browser in a file dialog): no editor-type menu or
            area options. */
        fixed?:  boolean;
    }

    let { area, menus, left, centre, right, fixed: fixed_prop = false }: Props = $props();

    // The pop-up window's editor isn't an area of the layout either, Home's area can't change
    // (docs/editors/dashboard/home.md), and a canvas's own is no editor type.
    // A phone's area is no area of the layout either, but has Back (docs/editors/window/phone.md).
    const on_phone = $derived(isApart(area.id));
    const fixed = $derived(fixed_prop || on_phone || area.id === popup.area.id || isHomeArea(area.id) || area.type === 'canvas');
    const back = $derived(area.back?.at(-1));

    const shown = $derived(menus?.() ?? []);

    const settings = $derived(area.settings?.[area.type]);
    const visible = $derived(fixed_prop || headerShown(area));
    // A widget on a canvas is its window, and a full-screen area is alone: no header, nor a tab
    // to show one (docs/editors/window/workspaces.md#full-screen).
    const bare = $derived(!fixed_prop && (isWidgetArea(area.id) || isFullScreen(area.id)));
    const bottom = $derived(!fixed_prop && !!settings?.header_bottom);
    // On a phone the menus are one button, leaving the header's room to what the editor shows.
    const collapsed = $derived(!fixed_prop && (on_phone || !!settings?.menus_collapsed));

    /** Show Menus off: the menus as submenus of one button. On a phone, which has no top bar,
        Undo and Redo too, after them (docs/editors/window/phone.md). */
    const folded = (): MenuButtonItem[] => [
        ...withQuickItems(shown.map((m) => ({ id: m.id, label: m.label, disabled: m.disabled, children: m.items() })), area.type, area.type),
        // The top bar's own Undo and Redo, so named (`top:edit/undo`) and put into Global's.
        ...(on_phone ? withQuickItems(undoItems().map((x, i) => ({ ...x, separator: i === 0 && shown.length > 0 })), 'top', 'global', ['edit']) : [])
    ];

    $effect(() => {
        const list = menus;
        if (list) return setAreaMenus(area.id, list);
    });

    const info = $derived(EDITORS[area.type]);

    /** The Editor Type menu, under its button (`owner`). */
    let typing = $state<{ x: number; y: number; owner: HTMLElement } | null>(null);

    function toggle_types(e: MouseEvent) {
        const owner = e.currentTarget as HTMLElement, r = owner.getBoundingClientRect();
        typing = typing ? null : { x: line_start(r), y: r.bottom + 2, owner };
    }

    let menu = $state<{ x: number; y: number } | null>(null);

    // Too narrow, it scrolls sideways, dragged on its empty space too.
    const scroll = sideScroll((at, el) => at === el || at.classList.contains('ah-side') || at.classList.contains('ah-centre'));

    function contextmenu(e: MouseEvent) {
        // Fields in the header keep the browser's menu (copy, paste).
        // The file dialog's File Browser has no area options; Home and the pop-up have the header's.
        if ((e.target as HTMLElement).closest('input, textarea') || fixed_prop || on_phone) return;
        e.preventDefault();
        menu = { x: e.clientX, y: e.clientY };
    }

</script>

{#if bare}
    <!-- The window's bar is its header. -->
{:else if !visible}
    <div class="ah-hidden" class:ah-hidden--bottom={bottom}>
        <button
            type="button"
            class="ah-tab"
            aria-label={t('Show header')}
            data-tooltip={tip('Show Header')}
            onclick={() => (editorSettings(area).header_hidden = false)}
            oncontextmenu={contextmenu}
        >
            <Icon icon={bottom ? 'lucide:chevron-up' : 'lucide:chevron-down'} size="0.75rem" colour="currentColor" />
        </button>
    </div>
{:else}
<div class="ah" class:ah--bottom={bottom} role="toolbar" aria-label={t('{editor} header', { editor: info.label })} tabindex="-1" oncontextmenu={contextmenu} {@attach scroll}>
    <div class="ah-side">
        {#if !fixed}
            <Button
                size="xs" compact
                variant={typing ? 'solid' : 'ghost'}
                icon={info.icon}
                aria_label={t('Editor type: {editor}', { editor: info.label })}
                tooltip={tip('Editor type: {editor}', { editor: info.label })}
                onclick={toggle_types}
            />
        {/if}
        {#if back && on_phone}
            <!-- On a phone, its arrow alone, leaving the header's room to what it shows. -->
            <Button size="xs" compact icon="lucide:arrow-left" aria_label={t('Back')} tooltip={tip('Back to {place}', { place: back.label })} onclick={() => goBack(area)} />
        {:else if back && !fixed}
            <!-- In the primary colour, as Run is, so it isn't missed (a26c). -->
            <Button size="xs" compact icon="lucide:arrow-left" tooltip={tip('Back to {place}', { place: back.label })} onclick={() => goBack(area)}>{t('Back')}</Button>
        {/if}
        {#if collapsed && (shown.length || on_phone)}
            <MenuButton size="xs" compact icon="lucide:menu" aria_label={t('Menus')} tooltip={shown.length ? tip('Menus ({menus})', { menus: listOf(shown.map((m) => m.label)) }) : tip('Undo and Redo')} items={folded} />
        {:else}
            <div class="ah-menus" data-menubar>
            {#each shown as m (m.id)}
                {#if m.open}
                    {@const open = m.open}
                    <Button size="xs" compact variant="ghost" aria_haspopup="menu" disabled={m.disabled} onclick={(e) => open(e.currentTarget as HTMLElement)}>{m.label}</Button>
                {:else}
                    <MenuButton size="xs" compact label={m.label} items={() => withQuickItems(m.items(), area.type, area.type, [m.id], [m.label])} disabled={m.disabled} searchable={m.searchable} />
                {/if}
            {/each}
            </div>
        {/if}
        {@render left?.()}
    </div>
    <div class="ah-centre">
        {@render centre?.()}
    </div>
    <div class="ah-side ah-side--right">
        {#if info.records}
            <!-- A record editor saves as it changes: say so
                 (docs/editors/window/saving-and-undo.md#saving). -->
            {@const state = writeState(info.records)}
            <div
                class="ah-saved"
                class:is-failed={state === 'failed'}
                class:is-phone={on_phone}
                role="status"
                data-tooltip={state === 'failed' ? tip('The last change couldn’t be saved: the log says why') : tip('Changes here are saved as you make them')}
            >
                {#if state === 'saving'}
                    <Spinner size="0.6rem" /><div>{t('Saving…')}</div>
                {:else if state === 'failed'}
                    <Icon icon="lucide:triangle-alert" size="0.75rem" colour="currentColor" /><div>{t('Not saved')}</div>
                {:else}
                    <Icon icon="lucide:check" size="0.75rem" colour="currentColor" /><div>{t('Saved')}</div>
                {/if}
            </div>
        {/if}
        {@render right?.()}
    </div>
</div>
{/if}

{#if typing}
    <EditorTypeMenu {area} x={typing.x} y={typing.y} owner={typing.owner} onclose={() => (typing = null)} />
{/if}

{#if menu}
    <PopupMenu
        compact
        title={t('Area')}

        x={menu.x}
        y={menu.y}
        items={withQuickItems(areaMenu(area.id), 'area', area.type)}
        onpick={(item) => (item as MenuButtonItem).onclick?.()}
        onclose={() => (menu = null)}
    />
{/if}

<style>

    .ah {
        display:               grid;
        /* The middle centred; nothing narrower than what it holds. Too narrow for it all, the
           header scrolls (by the wheel or a drag, without a scrollbar), as Blender's does. */
        grid-template-columns: minmax(min-content, 1fr) auto minmax(min-content, 1fr);
        align-items:           center;
        gap:                   var(--space-xs);
        height:                var(--window-header-height);
        padding-inline:        var(--space-2xs);
        background:            var(--window-header-bg);
        border-bottom:         var(--border-width-sm) solid var(--colour-border-default);
        font-size:             var(--font-size-xs);
        outline:               none;
        min-width:             0;
        overflow-x:            auto;
        overflow-y:            hidden;
        scrollbar-width:       none;
        /* Editors can size what they put in the middle to the header (`cqi`). */
        container-type:        inline-size;
    }

    /* At the bottom: after the editor's body and its footer (every header sits in a flex column). */
    .ah--bottom {
        order:         2;
        border-bottom: none;
        border-top:    var(--border-width-sm) solid var(--colour-border-default);
    }

    /* Hidden: no height, and a tab over the editor's edge to bring it back. */
    .ah-hidden {
        position: relative;
        z-index:  var(--z-sticky);
        height:   0;
        flex:     none;
    }

    .ah-hidden--bottom { order: 2; }

    .ah-tab {
        position:        absolute;
        top:             0;
        /* Centred: clear of the corners' action zones, and of what editors keep in theirs (the
           canvas's zoom buttons and attribution). */
        left:            50%; /* physical: centred */
        transform:       translateX(-50%);
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           1.75rem;
        height:          0.875rem;
        padding:         0;
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-top:      none;
        border-radius:   0 0 var(--radius-sm) var(--radius-sm);
        background:      var(--window-header-bg);
        color:           var(--colour-text-secondary);
        opacity:         0.6;
        cursor:          pointer;
        transition:      opacity var(--duration-fast) var(--ease-out);
    }

    .ah-hidden--bottom .ah-tab {
        top:           auto;
        bottom:        0;
        border-top:    var(--border-width-sm) solid var(--colour-border-default);
        border-bottom: none;
        border-radius: var(--radius-sm) var(--radius-sm) 0 0;
    }

    .ah-tab:hover { opacity: 1; color: var(--colour-text-primary); }
    .ah-tab:focus-visible { opacity: 1; outline: none; box-shadow: var(--shadow-focus-ring); }

    .ah-side {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        min-width:   0;
        overflow:    hidden;
    }

    /* Only marks the row of menus (Left and Right go between them): laid out as if not there. */
    .ah-menus { display: contents; }

    /* `safe`: when it overflows, the far end clips, not the start. */
    .ah-side--right { justify-content: safe flex-end; }

    .ah-saved {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        padding:     0 var(--space-xs);
        flex-shrink: 0;
        font-size:   var(--font-size-xs);
        /* Secondary, not tertiary: small text on the header reads at 4.5:1 or more. */
        color:       var(--colour-text-secondary);
        white-space: nowrap;
    }

    .ah-saved.is-failed { color: var(--colour-feedback-error); }

    /* On a phone, or in a header too narrow for the words (30rem, a widget's or a split area's),
       its icon alone; the words are still read out and in its tooltip. */
    .ah-saved.is-phone > div:last-child {
        position:  absolute;
        width:     1px;
        height:    1px;
        overflow:  hidden;
        clip-path: inset(50%);
    }

    @container (max-width: 30rem) {
        .ah-saved > div:last-child {
            position:  absolute;
            width:     1px;
            height:    1px;
            overflow:  hidden;
            clip-path: inset(50%);
        }
    }

    /* As wide as what it holds at the least, which sizes itself to the header (`cqi`). */
    .ah-centre {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-width:   min-content;
    }

</style>
