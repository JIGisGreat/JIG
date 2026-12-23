<!-- A canvas's notes in view (docs/editors/window/canvas-items.md#notes-on-a-canvas), its texts,
     pictures and frames among them, on its plane in one stack with the windows (./stack.ts): each
     moved, resized and selected with them (./arrange.svelte.ts), a note or a text written in and a
     frame renamed on a double-click, and its right-click menu. Its frames are fitted round what's
     in them after every change (./frames.ts), as the Node Editor's are. -->
<script lang="ts">

    import NoteCard from './NoteCard.svelte';
    import PictureCard from './PictureCard.svelte';
    import FrameCard from './FrameCard.svelte';
    import type { Canvas, CanvasNote, Workspace } from '../layout.svelte.ts';
    import { openContextMenu } from '../context-menu.svelte.ts';
    import type { Arrange } from './arrange.svelte.ts';
    import { isFrame, isPicture, isText, raiseNote } from './notes.svelte.ts';
    import { frameItems, holding, renameFrame } from './frames.svelte.ts';
    import { fitFrames } from './frames.ts';
    import { noteWritten } from './text.svelte.ts';
    import { frameMenu, noteMenu, pictureMenu, stacked } from './menus.ts';
    import { orderItem } from './order.svelte.ts';
    import { alignItem } from './align.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        ws:      Workspace;
        canvas:  Canvas;
        arrange: Arrange;
        /** The notes in view or near it. */
        shown:   CanvasNote[];
        /** Each one's `z-index`, from the stack (./stack.ts). */
        z:       Map<string, number>;
        u:       number;
        /** The note being written in. */
        writing: string | null;
    }

    let { ws, canvas, arrange, shown, z, u, writing = $bindable() }: Props = $props();

    // A window or a note moved, resized or grown, its frames follow it.
    $effect(() => fitFrames(canvas));

    const holds = $derived(holding(canvas));

    /** A right-click acts on every note selected, the one clicked among them. */
    function menu(e: MouseEvent, note: CanvasNote) {
        e.preventDefault();
        e.stopPropagation();
        if (!arrange.selected.includes(note.id)) arrange.selected = [note.id];
        const notes = canvas.notes ?? [];
        const ids = arrange.selected.filter((s) => notes.some((n) => n.id === s));
        const deleted = () => (arrange.selected = arrange.selected.filter((s) => !ids.includes(s)));
        const order = orderItem(ws, stacked(canvas, arrange.selected));
        const align = alignItem(ws, stacked(canvas, arrange.selected));
        const frames = frameItems(ws, stacked(canvas, arrange.selected), (f) => {
            arrange.selected = [f.id];
            writing = f.id;
        });
        if (isFrame(note)) return openContextMenu(e.clientX, e.clientY, frameMenu(ws, ids, note, { rename: () => (writing = note.id), align, frames, deleted }), t('Frame'));
        if (isPicture(note)) return openContextMenu(e.clientX, e.clientY, pictureMenu(ws, ids, note, { align, order, frames, deleted }), t('Picture'));
        openContextMenu(e.clientX, e.clientY, noteMenu(ws, ids, note, { edit: () => (writing = note.id), align, order, frames, deleted }), isText(note) ? t('Text') : t('Note'));
    }

    function written(note: CanvasNote, text: string) {
        if (writing === note.id) writing = null;
        noteWritten(ws, note, text);
        // An empty text goes.
        const left = canvas.notes ?? [];
        arrange.selected = arrange.selected.filter((s) => s !== note.id || left.some((n) => n.id === s));
    }

</script>

{#each shown as note (note.id)}
    {#if isFrame(note)}
        <FrameCard
            {note}
            {u}
            z={z.get(note.id) ?? 0}
            selected={arrange.selected.includes(note.id)}
            holding={holds.has(note.id)}
            editing={writing === note.id}
            onpress={(e) => arrange.startMove(e, note)}
            onedge={(e, edge) => arrange.startResize(e, note, edge)}
            onmenu={(e) => menu(e, note)}
            onedit={() => (writing = note.id)}
            onnamed={(name) => {
                if (writing === note.id) writing = null;
                renameFrame(ws, note.id, name);
            }}
        />
    {:else if isPicture(note)}
        <PictureCard
            {note}
            {u}
            z={z.get(note.id) ?? 0}
            selected={arrange.selected.includes(note.id)}
            onpress={(e) => arrange.startMove(e, note)}
            onedge={(e, edge) => arrange.startResize(e, note, edge)}
            onused={() => raiseNote(canvas, note.id)}
            onmenu={(e) => menu(e, note)}
        />
    {:else}
    <NoteCard
        {note}
        {u}
        z={z.get(note.id) ?? 0}
        selected={arrange.selected.includes(note.id)}
        editing={writing === note.id}
        onpress={(e) => arrange.startMove(e, note)}
        onedge={(e, edge) => arrange.startResize(e, note, edge)}
        onused={() => raiseNote(canvas, note.id)}
        onmenu={(e) => menu(e, note)}
        onedit={() => (writing = note.id)}
        onwritten={(text) => written(note, text)}
    />
    {/if}
{/each}
