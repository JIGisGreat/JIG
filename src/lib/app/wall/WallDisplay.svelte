<!-- A wall display (docs/editors/dashboard/wall-display.md): `/full/<dashboard>` shows one
     dashboard as a full-screen area shows it, without the window's top bar, headers or status bar,
     the corner's button putting the browser in full screen, as it needs a click to. It keeps the
     screen awake (`wall.ts`), draws the dashboard again when the engine comes back after a
     restart, and keeps its session in use. It loads the layout for the look and never saves it:
     the wall's area is its own, in no workspace. Its dashboard is view-only (the space's
     `view_only`): used, never changed. What's done with it is easy to take back
     (`wall-undo.svelte.ts`): a toast with Undo after each step, Ctrl+Z and Ctrl+Shift+Z, and
     deletes that ask first. The editors that change the setup are view-only or a notice
     (`wall-mode.svelte.ts`). -->
<script lang="ts">

    import { onMount, untrack } from 'svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import PopupMenu from '#lib/components/PopupMenu.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import { registry } from '#lib/graph/registry.svelte.ts';
    import { findDashboard } from '#lib/editors/dashboard/dashboards.svelte.ts';
    import Area from '../Area.svelte';
    import FullScreenCorner from '../FullScreenCorner.svelte';
    import { closeContextMenu, contextMenu } from '../context-menu.svelte.ts';
    import { connectEvents, engine } from '../engine.svelte.ts';
    import { enterBrowserFullScreen, fullArea } from '../full-screen.svelte.ts';
    import { layout, type AreaLeaf } from '../layout.svelte.ts';
    import { connectWindow, followLook } from '../window-start.svelte.ts';
    import { undoKey } from '../undo.svelte.ts';
    import { keepAwake, keepSignedIn } from './wall.ts';
    import { answerWall, followWallUndo, wallAsking } from './wall-undo.svelte.ts';
    import { setWall, WALL_AREA } from './wall-mode.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The dashboard's id, as in its key `dashboard:<id>`. */
        dashboard: string;
    }

    let { dashboard }: Props = $props();

    // Before its areas are drawn: what changes the setup is view-only or not shown here.
    setWall(true);

    // svelte-ignore state_referenced_locally
    const key = `dashboard:${dashboard.replace(/^dashboard:/, '')}`;
    // svelte-ignore state_referenced_locally
    const area = $state<AreaLeaf>({ kind: 'area', id: WALL_AREA, type: 'dashboard', spaces: { dashboard: { dashboard: key, view_only: true } }, settings: {} });

    const name = $derived(findDashboard(key)?.name);
    // The tab's name, the dashboard's.
    const title = $derived(name ? t('{name} – JIG', { name }) : 'JIG');

    // Whether the browser is in full screen, for the corner's button.
    let full = $state(false);

    // Drawn again when the engine comes back, so what changed meanwhile is read and its forms
    // and widgets run again.
    let drawn = $state(0);
    let was = false;
    let lost = false;
    $effect(() => {
        const on = engine.connected;
        untrack(() => {
            if (!on && was) lost = true;
            else if (on && lost) {
                lost = false;
                drawn++;
            }
            was = on;
        });
    });

    let retry: ReturnType<typeof setTimeout> | undefined;

    /** Reach the engine, again every few seconds while it's away: no one may be there to press Retry. */
    async function connect() {
        await connectWindow();
        if (registry.status === 'error') retry = setTimeout(connect, 5000);
    }

    onMount(() => {
        // Its header is hidden as a full-screen area's is.
        fullArea.id = area.id;
        connectEvents();
        void connect();
        const awake = keepAwake();
        const signed = keepSignedIn();
        const undoing = followWallUndo();
        const changed = () => (full = !!document.fullscreenElement);
        document.addEventListener('fullscreenchange', changed);
        changed();
        return () => {
            clearTimeout(retry);
            awake();
            signed();
            undoing();
            document.removeEventListener('fullscreenchange', changed);
            if (fullArea.id === area.id) fullArea.id = null;
            setWall(false);
        };
    });

    followLook();

    function toggle() {
        if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined);
        else enterBrowserFullScreen();
    }

</script>

<svelte:window onkeydown={(e) => !wallAsking.answer && undoKey(e)} />

<svelte:head>
    <title>{title}</title>
</svelte:head>

<div class="wall win-chrome">
    {#if registry.status === 'ready' && layout.ready}
        {#key drawn}
            <Area {area} />
        {/key}
    {:else}
        <div class="wall-message" role="status">
            <Spinner size="1rem" />
            {registry.status === 'error' ? t("Can't reach the engine: trying again…") : t('Connecting to the engine…')}
        </div>
    {/if}
    <!-- The menus its editors open on right-click, drawn as the window draws them. -->
    {#if contextMenu.open}
        {@const m = contextMenu.open}
        <PopupMenu compact x={m.x} y={m.y} title={m.title} items={m.items} searchable={m.searchable} onpick={(item) => (item as MenuButtonItem).onclick?.()} onclose={closeContextMenu} />
    {/if}
    <ConfirmDialog
        open={!!wallAsking.answer}
        title={wallAsking.title}
        description={t('Undo brings it back.')}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => answerWall(true)}
        onclose={() => answerWall(false)}
    />
    <FullScreenCorner icon={full ? 'lucide:minimize' : 'lucide:fullscreen'} label={full ? t('Leave Full Screen') : t('Full Screen')} onclick={toggle} />
</div>

<style>

    .wall {
        display:     flex;
        width:       100%;
        height:      100%;
        overflow:    hidden;
        background:  var(--colour-bg-base);
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-primary);
    }

    .wall > :global(.area) { border-radius: 0; }

    .wall-message {
        display:         flex;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        flex:            1;
        font-size:       var(--font-size-sm);
        color:           var(--colour-text-secondary);
    }

</style>
