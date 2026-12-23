<!-- An area: shows the editor its type names. Shortcuts go to the area under the pointer,
     as in Blender. -->
<script lang="ts">

    import NodeEditor from '#lib/graph/NodeEditor.svelte';
    import InfoEditor from '#lib/editors/info/InfoEditor.svelte';
    import ResourceManager from '#lib/editors/assets/ResourceManager.svelte';
    import AgentsEditor from '#lib/editors/agents/AgentsEditor.svelte';
    import SkillsEditor from '#lib/editors/agents/SkillsEditor.svelte';
    import PromptsEditor from '#lib/editors/prompts/PromptsEditor.svelte';
    import FileBrowser from '#lib/editors/files/FileBrowser.svelte';
    import TextEditor from '#lib/editors/text/TextEditor.svelte';
    import SpreadsheetEditor from '#lib/editors/spreadsheet/SpreadsheetEditor.svelte';
    import DocumentViewer from '#lib/editors/document/DocumentViewer.svelte';
    import ImageViewer from '#lib/editors/image/ImageViewer.svelte';
    import VideoEditor from '#lib/editors/video/VideoEditor.svelte';
    import View3DEditor from '#lib/editors/view3d/View3DEditor.svelte';
    import SequencerEditor from '#lib/editors/sequencer/SequencerEditor.svelte';
    import TimelineEditor from '#lib/editors/timeline/TimelineEditor.svelte';
    import TerminalEditor from '#lib/editors/terminal/TerminalEditor.svelte';
    import ContainersEditor from '#lib/editors/containers/ContainersEditor.svelte';
    import DocsEditor from '#lib/editors/docs/DocsEditor.svelte';
    import AutomationsEditor from '#lib/editors/automations/AutomationsEditor.svelte';
    import TasksEditor from '#lib/editors/tasks/TasksEditor.svelte';
    import TaskEditor from '#lib/editors/tasks/TaskEditor.svelte';
    import EventEditor from '#lib/editors/calendar/EventEditor.svelte';
    import CalendarEditor from '#lib/editors/calendar/CalendarEditor.svelte';
    import ContactsEditor from '#lib/editors/contacts/ContactsEditor.svelte';
    import ContactEditor from '#lib/editors/contacts/ContactEditor.svelte';
    import MailEditor from '#lib/editors/mail/MailEditor.svelte';
    import DatabaseEditor from '#lib/editors/database/DatabaseEditor.svelte';
    import ChatsEditor from '#lib/editors/chat/ChatsEditor.svelte';
    import ChatEditor from '#lib/editors/chat/ChatEditor.svelte';
    import PreferencesEditor from '#lib/editors/preferences/PreferencesEditor.svelte';
    import { activeWorkspace, hover, inLayout, isHomeArea, isWidgetArea, layout, type AreaLeaf } from './layout.svelte.ts';
    import { areaBackground } from './appearance.svelte.ts';
    import Backdrop from './Backdrop.svelte';
    import AreaBroken from './AreaBroken.svelte';
    import DashboardEditor from '#lib/editors/dashboard/DashboardEditor.svelte';
    import LayoutEditor from '#lib/editors/layout/LayoutEditor.svelte';
    import WidgetViewer from '#lib/editors/layout/WidgetViewer.svelte';
    import ThemeEditor from '#lib/editors/theme/ThemeEditor.svelte';
    import SitesEditor from '#lib/editors/sites/SitesEditor.svelte';
    import { areaDrag, beginAreaDrag, cancelAreaDrag, endAreaDrag, moveAreaDrag, type Corner } from './area-drag.svelte.ts';
    import { direction, tip } from '#lib/i18n/i18n.svelte.ts';
    import WallNotice from './wall/WallNotice.svelte';
    import { wallUse } from './wall/wall-mode.svelte.ts';
    import { keepScroll } from './area-scroll.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    const CORNERS: Corner[] = ['tl', 'tr', 'bl', 'br'];

    // A maximized area is shown alone, the pop-up window's and a widget's aren't in the layout, and
    // Home's and a widget's on a canvas can't change: nothing to split into or join with.
    const corners = $derived(!activeWorkspace()?.maximized && inLayout(area.id) && !isHomeArea(area.id) && !isWidgetArea(area.id));

    let dragging = $state(false);

    function down(corner: Corner, e: PointerEvent) {
        if (e.button !== 0) return;
        e.preventDefault();
        e.stopPropagation();
        (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        dragging = true;
        beginAreaDrag(area.id, corner, e);
    }

    function up(e: PointerEvent) {
        if (!dragging) return;
        dragging = false;
        (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
        endAreaDrag();
    }

    function cancel() {
        dragging = false;
        cancelAreaDrag();
    }

    // Esc cancels, before anything else hears it.
    function keydown(e: KeyboardEvent) {
        if (!dragging) return;
        if (e.key === 'Escape') cancel();
        // Ctrl swaps instead of joining: show it as soon as the key goes down.
        e.stopPropagation();
        e.preventDefault();
    }

    const cursor = $derived(
        !dragging ? 'crosshair'
        : areaDrag.mode === 'split' ? (areaDrag.dir === 'row' ? 'col-resize' : 'row-resize')
        : areaDrag.mode === 'blocked' ? 'not-allowed'
        : areaDrag.mode === 'none' ? 'crosshair'
        : 'move'
    );

    // What's behind the editor: the area's own background, over Preferences'
    // (docs/editors/window/backgrounds.md). A dashboard draws its own, behind its widgets.
    const bg = $derived(area.type === 'dashboard' ? null : areaBackground(area));
    const shown = $derived(!!bg && (!!bg.picture || bg.layers.length > 0));

    let el = $state<HTMLElement>();

    // Areas can hold areas (a dashboard's widgets), so the one hovered is the innermost under the
    // pointer: each hears its own events, not those bubbling up from an area inside it.
    function enter(e: PointerEvent) {
        if ((e.target as Element | null)?.closest?.('[data-area]') !== el) return;
        hover(area.id);
    }

</script>

<svelte:window onkeydowncapture={keydown} />

<div class="area" class:has-backdrop={shown} dir={direction()} data-area={area.id} role="presentation" bind:this={el} onpointerover={enter} onpointerdown={enter} {@attach keepScroll(area.id, area.type)}>
    {#if bg && shown}
        <div class="area-backdrop">
            <Backdrop {...bg} />
        </div>
    {/if}
    {#if corners}
        {#each CORNERS as c (c)}
            <div
                class="area-corner area-corner--{c}"
                class:is-dragging={dragging}
                style="cursor: {cursor};"
                role="presentation"
                data-tooltip={tip('Drag into the area to split it, out over a neighbour to join them (Ctrl: swap)')}
                onpointerdown={(e) => down(c, e)}
                onpointermove={moveAreaDrag}
                onpointerup={up}
                onpointercancel={cancel}
                oncontextmenu={(e) => { e.preventDefault(); cancel(); }}
            ></div>
        {/each}
    {/if}
    {#key area.id}
        <!-- An editor that throws as it's drawn fails here and nowhere else, so a bad document in one
             area doesn't take the window with it. -->
        <svelte:boundary onerror={(e) => console.error(e)}>
        {#if wallUse(area.type) === 'notice'}
            <!-- An editor that changes the setup, on a wall display (wall-mode.svelte.ts). -->
            <WallNotice type={area.type} />
        {:else if area.type === 'node'}
            <NodeEditor {area} />
        {:else if area.type === 'assets'}
            <ResourceManager {area} />
        {:else if area.type === 'agents'}
            <AgentsEditor {area} />
        {:else if area.type === 'skills'}
            <SkillsEditor {area} />
        {:else if area.type === 'prompts'}
            <PromptsEditor {area} />
        {:else if area.type === 'files'}
            <FileBrowser {area} />
        {:else if area.type === 'text'}
            <TextEditor {area} />
        {:else if area.type === 'spreadsheet'}
            <SpreadsheetEditor {area} />
        {:else if area.type === 'document'}
            <DocumentViewer {area} />
        {:else if area.type === 'image'}
            <ImageViewer {area} />
        {:else if area.type === 'video'}
            <VideoEditor {area} />
        {:else if area.type === 'view3d'}
            <View3DEditor {area} />
        {:else if area.type === 'sequencer'}
            <SequencerEditor {area} />
        {:else if area.type === 'timeline'}
            <TimelineEditor {area} />
        {:else if area.type === 'docs'}
            <DocsEditor {area} />
        {:else if area.type === 'terminal'}
            <TerminalEditor {area} />
        {:else if area.type === 'automations'}
            <AutomationsEditor {area} />
        {:else if area.type === 'tasks'}
            <TasksEditor {area} />
        {:else if area.type === 'task'}
            <TaskEditor {area} />
        {:else if area.type === 'event'}
            <EventEditor {area} />
        {:else if area.type === 'calendar'}
            <CalendarEditor {area} />
        {:else if area.type === 'contacts'}
            <ContactsEditor {area} />
        {:else if area.type === 'contact'}
            <ContactEditor {area} />
        {:else if area.type === 'mail'}
            <MailEditor {area} />
        {:else if area.type === 'database'}
            <DatabaseEditor {area} />
        {:else if area.type === 'chats'}
            <ChatsEditor {area} />
        {:else if area.type === 'chat'}
            <ChatEditor {area} />
        {:else if area.type === 'dashboard'}
            <DashboardEditor {area} />
        {:else if area.type === 'layout'}
            <LayoutEditor {area} />
        {:else if area.type === 'widgetview'}
            <WidgetViewer {area} />
        {:else if area.type === 'theme'}
            <ThemeEditor {area} />
        {:else if area.type === 'containers'}
            <ContainersEditor {area} />
        {:else if area.type === 'sites'}
            <SitesEditor {area} />
        {:else if area.type === 'info'}
            <InfoEditor {area} />
        {:else}
            <PreferencesEditor {area} />
        {/if}
        {#snippet failed(error, reset)}
            <AreaBroken {area} {error} {reset} />
        {/snippet}
        </svelte:boundary>
    {/key}
</div>

<style>

    .area {
        position:       relative;
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
        background:     var(--colour-bg-base);
        border-radius:  var(--window-area-radius);
        overflow:       hidden;
        isolation:      isolate;
    }

    /* The background sits behind the editor, which lets it show through its own. */
    .area-backdrop {
        position:       absolute;
        inset:          0;
        z-index:        0;
        pointer-events: none;
    }

    .area.has-backdrop > :global(:not(.area-backdrop):not(.area-corner):not(.ah-hidden)) {
        position: relative;
        z-index:  1;
    }

    .area.has-backdrop { --xy-background-color: transparent; }
    .area.has-backdrop :global(.svelte-flow) { --xy-background-color: transparent; }

    /* Blender's action zones: a small triangle in each corner. */
    .area-corner {
        position:   absolute;
        z-index:    var(--z-sticky);
        width:      0.75rem;
        height:     0.75rem;
        background: transparent;
        transition: background var(--duration-fast) var(--ease-out);
    }

    .area-corner:hover,
    .area-corner.is-dragging { background: color-mix(in srgb, var(--colour-text-primary) 25%, transparent); }

    .area-corner--tl { top: 0;    left: 0;  clip-path: polygon(0 0, 100% 0, 0 100%); } /* physical: the corner a drag starts from */
    .area-corner--tr { top: 0;    right: 0; clip-path: polygon(0 0, 100% 0, 100% 100%); } /* physical: the corner a drag starts from */
    .area-corner--bl { bottom: 0; left: 0;  clip-path: polygon(0 0, 0 100%, 100% 100%); } /* physical: the corner a drag starts from */
    .area-corner--br { bottom: 0; right: 0; clip-path: polygon(100% 0, 100% 100%, 0 100%); } /* physical: the corner a drag starts from */

</style>
