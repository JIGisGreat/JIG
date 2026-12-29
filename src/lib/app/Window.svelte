<!-- JIG's window, after Blender's: the top bar with workspace tabs, the active
     workspace's areas, and the status bar (docs/editors/window/README.md); on a phone, one editor
     and a tab bar in their place (docs/editors/window/phone.md). -->
<script lang="ts">

    import { onMount, untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import { registry } from '#lib/graph/registry.svelte.ts';
    import EditorPopup from './EditorPopup.svelte';
    import WhatsNew from './whats-new/WhatsNew.svelte';
    import PreferencesEditor from '#lib/editors/preferences/PreferencesEditor.svelte';
    import AreaTree from './AreaTree.svelte';
    import CanvasWorkspace from './canvas/CanvasWorkspace.svelte';
    import Area from './Area.svelte';
    import AreaDragOverlay from './AreaDragOverlay.svelte';
    import TopBar from './TopBar.svelte';
    import NotificationsPanel from './NotificationsPanel.svelte';
    import StatusBar from './StatusBar.svelte';
    import VoiceNotePopup from './VoiceNotePopup.svelte';
    import { connectEvents } from './engine.svelte.ts';
    import { followFields, toggleDictation } from './dictating.svelte.ts';
    import '#lib/editors/calendar/reminders.svelte.ts';
    import './tray/tray.svelte.ts';
    import './sounds/events.ts';
    import './playing-media.svelte.ts';
    import './sounds/interactions.svelte.ts';
    import './show.ts';
    import { activeWorkspace, cycleWorkspace, findArea, layout, saveLayoutSoon, saveOnLeaving, toggleMaximized, workspaceAreas } from './layout.svelte.ts';
    import { followFullScreen, fullArea, fullScreenFor, leaveFullScreen, toggleFullScreen } from './full-screen.svelte.ts';
    import FullScreenCorner from './FullScreenCorner.svelte';
    import PhoneWindow from './phone/PhoneWindow.svelte';
    import { onPhone } from './phone/phone.svelte.ts';
    import { connectWindow as connect, followLook } from './window-start.svelte.ts';
    import { followHover } from './rehover.ts';
    import { overlayOpen } from '#lib/utils/overlay_open.ts';
    import { importDropped } from './sharing.svelte.ts';
    import { undoKey } from './undo.svelte.ts';
    import { autosaveTimer, saveHere } from './saving.svelte.ts';
    import SharingDialogs from './SharingDialogs.svelte';
    import FileDialog from '#lib/editors/files/FileDialog.svelte';
    import WindowDialogs from './WindowDialogs.svelte';
    import ImageOverlay from '#lib/graph/ImageOverlay.svelte';
    import { imageView } from '#lib/graph/images.svelte.ts';
    import DocFullScreen from '#lib/editors/document/DocFullScreen.svelte';
    import EditAsMarkdown from '#lib/editors/document/EditAsMarkdown.svelte';
    import { fullScreen } from '#lib/editors/document/documents.svelte.ts';
    import { appearance, effectColour } from './appearance.svelte.ts';
    import PopupMenu from '#lib/components/PopupMenu.svelte';
    import CommandPalette from '#lib/components/CommandPalette.svelte';
    import { palette, paletteItems, togglePalette } from './palette.svelte.ts';
    import { findMade, found, narrow } from './palette-found.svelte.ts';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { areaContextItems, closeContextMenu, contextMenu, openContextMenu } from './context-menu.svelte.ts';
    import { withQuickItems } from './quick-items.ts';
    import { quickKey, quickMenu, quickScope } from './quick-menu.svelte.ts';
    import QuickMenu from './QuickMenu.svelte';
    import { editable } from './editable.ts';
    import { preferences } from '#lib/state/preferences.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    // Opened from the Edit menu or File › Restore Defaults (src/lib/state/preferences.svelte.ts).
    const prefs = preferences;

    const ws = $derived(activeWorkspace());

    // The page never scrolls behind the window, so a dialog's own lock (`overflow: hidden` on the
    // body) changes nothing: in Firefox that change rebuilt the page's boxes, and every scrolled
    // strip and list (the workspace tabs) went back to its start (E94).
    $effect(() => {
        document.body.classList.add('win-page');
        return () => document.body.classList.remove('win-page');
    });
    // Chosen by the width alone; the desktop's layout is never changed by it.
    const phone = $derived(onPhone());
    const maximized = $derived(ws?.maximized ? findArea(ws.maximized) : undefined);
    // Told apart from a workspace of one area by an outline, as Preferences › Themes has it (E37).
    const outline = $derived(maximized && appearance.maximized.outline
        ? `color-mix(in srgb, ${effectColour(appearance.maximized.colour)} ${appearance.maximized.opacity}%, transparent)` : null);

    // The full-screen area (docs/editors/window/workspaces.md#full-screen), while it's still the
    // active workspace's: switching workspaces returns.
    const full = $derived(fullArea.id && ws && !phone ? workspaceAreas(ws).find((a) => a.id === fullArea.id) : undefined);
    $effect(() => {
        if (fullArea.id && layout.ready && !full) untrack(leaveFullScreen);
    });

    onMount(() => {
        connectEvents();
        connect();
        const stop = followFullScreen();
        const unfollow = followFields();
        const unhover = followHover();
        return () => {
            stop();
            unfollow();
            unhover();
        };
    });

    // Save the layout whenever it changes, and what's waiting at once as the page is left or hidden.
    $effect(() => saveLayoutSoon());
    $effect(() => saveOnLeaving());

    // Preferences › Save & Load (docs/editors/preferences/save-and-load.md).
    $effect(() => autosaveTimer());

    // The theme, fonts, Resolution Scale and Reduce Motion.
    followLook();

    // Built as it opens, as a menu's items are, so it doesn't change under the pointer.
    const palette_items = $derived(palette.open ? untrack(() => paletteItems(palette.area)) : { items: [], recent: [] });

    /** The command palette: F3, as Blender's menu search, and Ctrl+K, as most apps have it
        (docs/editors/window/commands.md#command-palette), while typing too. A terminal keeps both
        for the programs in it. */
    function paletteKey(e: KeyboardEvent): boolean {
        const ctrl = e.ctrlKey || e.metaKey;
        const f3 = e.key === 'F3' && !ctrl && !e.altKey && !e.shiftKey;
        const k = ctrl && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'k';
        if (!(f3 || k) || imageView.shown || fullScreen.path || (e.target as HTMLElement | null)?.closest?.('.xterm')) return false;
        e.preventDefault();
        e.stopPropagation();
        if (!e.repeat) togglePalette();
        return true;
    }

    /** Ctrl+Shift+Space starts and stops dictating into the field with the caret, while typing
        too (docs/editors/window/status-bar.md#dictation). */
    function dictateKey(e: KeyboardEvent): boolean {
        if (!(e.ctrlKey || e.metaKey) || !e.shiftKey || e.altKey || e.key !== ' ') return false;
        if ((e.target as HTMLElement | null)?.closest?.('.xterm')) return false;
        e.preventDefault();
        e.stopPropagation();
        if (!e.repeat) void toggleDictation();
        return true;
    }

    /** Ctrl+S is always the window's, so it never reaches the browser's Save dialog, and works
        while typing, as in Blender (docs/editors/window/saving-and-undo.md#saving). A terminal
        keeps it for the programs in it (nano saves with it). */
    function keydowncapture(e: KeyboardEvent) {
        if (paletteKey(e) || dictateKey(e) || fullScreenKey(e)) return;
        if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || e.key.toLowerCase() !== 's') return;
        if ((e.target as HTMLElement | null)?.closest?.('.xterm')) return;
        e.preventDefault();
        e.stopPropagation();
        if (!e.repeat) saveHere();
    }

    /** Ctrl+Alt+Space, Blender's Toggle Fullscreen Area, and Esc while one is shown, unless Esc
        has a pop-up to close or a field has it (docs/editors/window/workspaces.md#full-screen). */
    function fullScreenKey(e: KeyboardEvent): boolean {
        if (phone) return false;
        const esc = e.key === 'Escape' && !!fullArea.id && !overlayOpen() && !editable(e.target) && !imageView.shown && !fullScreen.path;
        const keys = (e.ctrlKey || e.metaKey) && e.altKey && !e.shiftKey && e.code === 'Space';
        if (!esc && !keys) return false;
        // A Document Viewer has its own Full Screen on the keys (docs/editors/document-viewer.md#full-screen).
        if (keys && (imageView.shown || fullScreen.path || findArea(layout.hovered)?.type === 'document')) return false;
        const id = fullArea.id ?? fullScreenFor(layout.hovered);
        if (!id) return false;
        e.preventDefault();
        e.stopPropagation();
        if (!e.repeat) toggleFullScreen(id);
        return true;
    }

    function keydown(e: KeyboardEvent) {
        // Alt+Q, the Quick Menu (docs/editors/preferences/interface.md#pies), in every editor.
        if (!imageView.shown && !fullScreen.path && quickKey(e)) return;
        const ctrl = e.ctrlKey || e.metaKey;
        // Nothing acts unseen behind a full-size image or a PDF (docs/graph/images/image-values.md#preview).
        if (!ctrl || e.altKey || imageView.shown || fullScreen.path) return;
        // Global undo (docs/editors/window/saving-and-undo.md#undo); text fields keep their own.
        if (undoKey(e)) return;
        // A phone has no layout to maximize in or workspaces to switch.
        if (phone && (e.key === ' ' || e.key === 'PageUp' || e.key === 'PageDown')) return;
        if (e.key === ' ' && !e.shiftKey && layout.hovered) {
            toggleMaximized(layout.hovered);
            e.preventDefault();
        } else if (e.key === 'PageUp' || e.key === 'PageDown') {
            cycleWorkspace(e.key === 'PageUp' ? -1 : 1);
            e.preventDefault();
        }
    }

    // A JIG file dropped on the window is imported (docs/library/sharing/importing.md).
    const has_files = (e: DragEvent) => !!e.dataTransfer?.types.includes('Files');

    function dragover(e: DragEvent) {
        if (has_files(e)) e.preventDefault();
    }

    async function drop(e: DragEvent) {
        if (!has_files(e)) return;
        e.preventDefault();
        await importDropped(e);
    }

    // Right-click with nothing more specific under the pointer: the area's header menus
    // (docs/editors/window/commands.md#context-menus). Editors that show their own menu prevent
    // this. Where there's no menu, there's none at all: only text fields keep the browser's (f251).
    function contextmenu(e: MouseEvent) {
        if (e.defaultPrevented || editable(e.target)) return;
        e.preventDefault();
        if (e.shiftKey || e.ctrlKey || e.metaKey) return;
        const area = (e.target as HTMLElement).closest?.<HTMLElement>('[data-area]')?.dataset.area;
        const items = area ? withQuickItems(areaContextItems(area), quickScope(area), quickScope(area)) : [];
        if (items.length) openContextMenu(e.clientX, e.clientY, items);
    }

    // On Linux a middle click pastes the primary selection into the focused text, and hover
    // doesn't move focus: panning a node editor pasted into a Text Editor (255e). Only a middle
    // click on a text field (or a link) keeps its default.
    function middle_click(e: MouseEvent) {
        if (e.button !== 1 || editable(e.target) || (e.target as HTMLElement).closest?.('a')) return;
        e.preventDefault();
    }

</script>

<svelte:window
    onkeydown={keydown}
    onkeydowncapture={keydowncapture}
    ondragover={dragover}
    ondrop={drop}
    oncontextmenu={contextmenu}
    onmouseupcapture={middle_click}
    onauxclickcapture={middle_click}
/>

<div class="win" class:is-full={!!full} class:is-phone={phone}>
    {#if !full && !phone}<TopBar />{/if}

    <div class="win-main">
        {#if registry.status === 'ready' && layout.ready && ws}
            <div class="win-areas" class:is-outlined={!!outline && !full && !phone} style:--win-max-outline={outline} data-area-root>
                {#if phone}
                    <PhoneWindow />
                {:else if full}
                    <Area area={full} />
                    <FullScreenCorner icon="lucide:minimize" label={t('Back to Previous (Esc)')} onclick={leaveFullScreen} />
                {:else if maximized}
                    <Area area={maximized} />
                {:else}
                    {#key ws.id}
                        {#if ws.canvas}
                            <CanvasWorkspace {ws} canvas={ws.canvas} />
                        {:else if ws.root}
                            <AreaTree node={ws.root} />
                        {/if}
                    {/key}
                {/if}
            </div>
        {:else if registry.status === 'error'}
            <div class="win-message" role="alert">
                <div>{#each t.parts("Can't reach the engine ({error}). Start it with {command}.", { error: registry.error, command: 'npm run dev:engine' }) as part, i (i)}{#if typeof part !== 'string'}{#if part.name === 'command'}<code>{part.value}</code>{:else}{part.value}{/if}{:else}{part}{/if}{/each}</div>
                <Button size="sm" onclick={connect}>{t('Retry')}</Button>
            </div>
        {:else}
            <div class="win-message"><Spinner size="1rem" /> {t('Connecting to the engine…')}</div>
        {/if}
    </div>

    {#if !full && !phone}<StatusBar />{/if}
</div>

<VoiceNotePopup />

<AreaDragOverlay />
{#if quickMenu.open}
    <QuickMenu {...quickMenu.open} onclose={() => (quickMenu.open = null)} />
{/if}
{#if contextMenu.open}
    {@const m = contextMenu.open}
    <PopupMenu
        compact
        x={m.x}
        y={m.y}
        title={m.title}
        items={m.items}
        searchable={m.searchable}
        onpick={(item) => (item as MenuButtonItem).onclick?.()}
        onclose={closeContextMenu}
    />
{/if}
<CommandPalette
    bind:open={palette.open}
    items={palette_items.items}
    recent={palette_items.recent}
    label={t('Command Palette')}
    placeholder={t('Search menus and what you’ve made…')}
    found={found.items}
    pending={found.pending}
    notes={found.notes}
    note={found.note}
    onquery={findMade}
    {narrow}
    hint={t('Type agent: or commands: to narrow')}
/>
<WindowDialogs />
<EditorPopup />
<WhatsNew />
<NotificationsPanel />
<SharingDialogs />
<FileDialog />
<ImageOverlay />
<DocFullScreen />
<EditAsMarkdown />

<Modal bind:open={prefs.open} title={t('Preferences')} size="xl">

    <div class="win-prefs win-chrome">
        <PreferencesEditor />
    </div>
</Modal>

<style>

    .win {
        display:            grid;
        grid-template-rows:    auto minmax(0, 1fr) auto;
        /* So what an area holds (a board's columns) scrolls in it rather than widening the window. */
        grid-template-columns: minmax(0, 1fr);
        width:              100%;
        height:             100%;
        overflow:           hidden;
        background:         var(--window-gap-bg);
        font-family:        var(--font-family-body);
        font-size:          var(--font-size-xs);
        color:              var(--colour-text-primary);
    }

    /* A full-screen area: the area alone, edge to edge (docs/editors/window/workspaces.md#full-screen). */
    .win.is-full { grid-template-rows: minmax(0, 1fr); }
    .win.is-full .win-main { padding: 0; }
    .win.is-full .win-areas > :global(.area) { border-radius: 0; }

    /* A phone's window: its editor and tab bar fill the screen. */
    /* A phone's window is the visual viewport, so the on-screen keyboard never covers it (iOS's
       Safari only shrinks that; `phone/keyboard.ts`). */
    .win.is-phone {
        position:           fixed;
        inset-inline:       0;
        top:                var(--phone-top, 0px);
        height:             var(--phone-height, 100dvh);
        grid-template-rows: minmax(0, 1fr);
    }
    .win.is-phone .win-main { padding: 0; }

    .win-main {
        position: relative;
        display:  flex;
        padding:  0 var(--window-gap);
        min-height: 0;
    }

    .win-areas {
        position:   relative;
        display:    flex;
        flex:       1;
        min-width:  0;
        min-height: 0;
    }

    /* Over the area, so its editor's canvas doesn't cover it, and never in the way of the pointer. */
    .win-areas.is-outlined::after {
        content:        '';
        position:       absolute;
        inset:          0;
        border:         var(--border-width-md) solid var(--win-max-outline);
        border-radius:  var(--window-area-radius);
        pointer-events: none;
        z-index:        var(--z-sticky);
    }

    .win-message {
        display:         flex;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        flex:            1;
        font-size:       var(--font-size-sm);
        background:      var(--colour-bg-base);
        border-radius:   var(--window-area-radius);
    }

    .win-prefs {
        display:    flex;
        height:     min(65dvh, 40rem);
        font-size:  var(--font-size-xs);
        color:      var(--colour-text-primary);
        border:     var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-md);
        overflow:   hidden;
    }
</style>
