<!-- The Video Sequencer (docs/editors/sequencer.md), Blender's: a sequence's strips in channels
     (`StripTimeline.svelte`), its Preview (`SequencePreview.svelte`, looked at as a
     `PreviewView`), or both, the Preview above, as the header's view type says, with its toolbar
     (`SequencerToolbar.svelte`), sidebar, whose Scopes read the Preview, and footer, the
     transport and Frame, as the Timeline's. The sequence is `sequencer.svelte.ts`'s, each edit an
     operation and an undo step (`sequence-edits.ts`); the playing is the clock of the sequence
     open for the file (`open-sequence.svelte.ts`), shared with every area showing it, which the
     strips' media follow whether a Preview is shown or not; gestures are
     `timeline-view.svelte.ts`'s, menus `sequencer-menus.ts`'s. -->
<script lang="ts">

    import { typing } from '#lib/app/undo.svelte.ts';
    import { untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaFooter from '#lib/app/AreaFooter.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { watchShown } from '#lib/app/watched.ts';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import EmptyState from '#lib/components/EmptyState.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import { baseName } from '../files/files.svelte.ts';
    import { addMarker } from './sequence-edits.ts';
    import { toggleSeconds } from '../timeline/time-items.ts';
    import { Sequencer } from './sequencer.svelte.ts';
    import { showSequence } from './sequencer-space.svelte.ts';
    import { cuts, type Strip } from './strips.ts';
    import { TimelineView } from './timeline-view.svelte.ts';
    import { VIEW_DEFAULTS } from '#lib/colour/view-transform.ts';
    import ScopesPanel from '../video/ScopesPanel.svelte';
    import PlaybackButtons from '../timeline/PlaybackButtons.svelte';
    import { PreviewView } from './preview-view.svelte.ts';
    import SequencePreview from './SequencePreview.svelte';
    import RenderDialog from './RenderDialog.svelte';
    import { renderAsk } from './render-video.svelte.ts';
    import SequencerSidebar from './SequencerSidebar.svelte';
    import SequencerToolbar from './SequencerToolbar.svelte';
    import StripTimeline from './StripTimeline.svelte';
    import {
        addFiles, addMenu, askRender, browseMenu, markerMenu, mute, newSequenceFile, openSequenceFile, playbackMenu, remove, selectMenu, sequenceMenu, split, stripMenu, viewMenu, viewTypes,
        type Editing
    } from './sequencer-menus.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const sq = new Sequencer(area);
    const space = sq.space;
    const view = new TimelineView(sq);
    const look = new PreviewView(space, () => {
        const media = sq.doc?.media;
        void media?.changed;
        return sq.info && media ? media.frameSize(sq.info) : { width: 0, height: 0 };
    });

    /** The Preview's canvas and each frame drawn on it, for the scopes. */
    let preview_canvas = $state<HTMLCanvasElement>();
    let drawn = $state(0);

    // The sequence shown, open for every area showing it: what it holds, its clock and media.
    $effect(() => sq.attach());
    $effect(() => {
        const info = sq.info;
        untrack(() => sq.prune(info));
    });
    $effect(() => watchShown(space.path ? [space.path] : []));
    // The sequence of the Sequencer used last: what Timelines show unless they keep their own.
    $effect(() => {
        if (layout.hovered === area.id && space.path) untrack(() => { layout.activeSequence = space.path; });
    });

    // svelte-ignore state_referenced_locally
    const editing: Editing = {
        area: area.id,
        leaf: area,
        sq,
        get player() { return sq.player; },
        view,
        look,
        show: (path) => showSequence(area, path),
        close: () => {
            sq.player.pause();
            space.path = null;
            space.selected = [];
            space.active = null;
        }
    };

    function context(e: MouseEvent, s: Strip | null, transition: boolean) {
        if (!sq.info) return;
        if (transition) openContextMenu(e.clientX, e.clientY, stripMenu(editing), t('Cross-dissolve'));
        else openContextMenu(e.clientX, e.clientY, s ? stripMenu(editing) : addMenu(editing), s ? t('Strip') : t('Add'));
    }

    /** The cuts the transport's jumps go to. */
    const keys = $derived(cuts(sq.info?.strips ?? []));

    // ── Keys ─────────────────────────────────────────────────────────────────

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || e.defaultPrevented || typing(e)) return;
        const ctrl = e.ctrlKey || e.metaKey;
        const key = e.key.toLowerCase();
        const grabbing = view.drag?.kind === 'move' && view.drag.grab;
        if (grabbing && (e.key === 'Escape' || e.key === 'Enter')) {
            if (e.key === 'Enter') view.release(e);
            else view.cancel();
        }
        else if (e.key === 'Escape' && view.cancel()) { /* a drag put back */ }
        else if (e.altKey && !ctrl && !e.shiftKey && key === 'o') openSequenceFile(editing);
        else if (ctrl && e.altKey && !e.shiftKey && key === 'r') askRender(editing);
        else if (e.altKey && !ctrl && key === 'a') sq.selectNone();
        else if (e.altKey && !ctrl && key === 'h') mute(editing, false);
        else if (ctrl && !e.altKey && key === 'i') sq.invert();
        else if (ctrl && !e.altKey && !e.shiftKey && key === 't') toggleSeconds(space);
        else if (ctrl || e.altKey) return;
        else if (e.shiftKey && key === 'a') openContextMenu(view.pointer.x, view.pointer.y, addMenu(editing), t('Add'));
        else if (e.shiftKey && e.key === 'Tab') space.snap = !space.snap;
        else if (e.key === ' ' && !e.shiftKey) sq.player.toggle();
        else if (e.key === 'ArrowLeft') e.shiftKey ? sq.player.toStart() : sq.player.step(-1);
        else if (e.key === 'ArrowRight') e.shiftKey ? sq.player.toEnd() : sq.player.step(1);
        else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') sq.player.jump(cuts(sq.info?.strips ?? []), e.key === 'ArrowUp' ? 1 : -1);
        else if (look.hovered && shows.preview && previewKey(e)) { /* the Preview's view */ }
        else if (key === 't' && !e.shiftKey) space.toolbar = !space.toolbar;
        else if (e.key === 'Home') view.frameAll();
        else if (e.code === 'NumpadDecimal') view.frameSelected();
        else if (e.code === 'NumpadAdd') view.zoomBy(1.25);
        else if (e.code === 'NumpadSubtract') view.zoomBy(1 / 1.25);
        else if (!sq.info) return;
        else if (key === 'a' && !e.shiftKey) sq.selectAll();
        else if (key === 'g' && !e.shiftKey) view.grab();
        else if (key === 'k' && !e.shiftKey) split(editing);
        else if ((key === 'x' && !e.shiftKey) || e.key === 'Delete') remove(editing);
        else if (key === 'h' && !e.shiftKey) mute(editing, true);
        else if (key === 'm' && !e.shiftKey) void addMarker(sq, sq.player.frame);
        else if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
        else return;
        e.preventDefault();
    }

    /** Home, Numpad 1, 2, 4 and 8, and Numpad + and − over the Preview, as the Media Player's. */
    function previewKey(e: KeyboardEvent): boolean {
        const digit = /^Numpad([1248])$/.exec(e.code)?.[1];
        if (e.key === 'Home') look.home();
        else if (digit && !e.shiftKey) look.zoomTo(1 / Number(digit));
        else if (e.code === 'NumpadAdd') look.zoomBy(1.25);
        else if (e.code === 'NumpadSubtract') look.zoomBy(1 / 1.25);
        else return false;
        return true;
    }

    const shows = $derived({ preview: space.view !== 'sequencer', channels: space.view !== 'preview' });

    // ── The split between the Preview and the channels ───────────────────────

    let body = $state<HTMLDivElement>();
    let splitting = false;

    function resize(e: PointerEvent) {
        if (!splitting || !body) return;
        const box = body.getBoundingClientRect();
        space.preview = Math.min(0.85, Math.max(0.15, (e.clientY - box.top) / box.height));
    }

</script>

<svelte:window onkeydown={keydown} onpointermove={resize} onpointerup={() => (splitting = false)} />

<AreaHeader {area} menus={() => [
    { id: 'sequence', label: t('Sequence'), items: () => sequenceMenu(editing) },
    { id: 'view', label: t('View'), items: () => viewMenu(editing) },
    { id: 'select', label: t('Select'), items: () => selectMenu(editing) },
    { id: 'add', label: t('Add'), items: () => addMenu(editing) },
    { id: 'strip', label: t('Strip'), items: () => stripMenu(editing) },
    { id: 'marker', label: t('Marker'), items: () => markerMenu(editing) },
    { id: 'playback', label: t('Playback'), items: () => playbackMenu(editing) }
]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:film"
            noun={t('sequence')}
            heading={t('Sequences')}
            browser={() => browseMenu(editing)}
            name={space.path ? (sq.info?.name || baseName(space.path)) : undefined}
            tooltip={space.path ?? undefined}
            onnew={() => newSequenceFile(editing)}
            new_title={tip('New sequence')}
            onopen={() => openSequenceFile(editing)}
            open_title={tip('Open a sequence')}
            onclose={space.path ? editing.close : undefined}
        />
    {/snippet}
    {#snippet right()}
        <SegmentedControl compact icon_only aria_label={t('View Type')} options={viewTypes()} value={space.view} onchange={(v) => (space.view = v as typeof space.view)} />
        <Button
            size="xs" compact
            variant={space.snap ? 'solid' : 'ghost'}
            icon="lucide:magnet"
            aria_label={t('Snapping')}
            tooltip={tip('Snapping ({key}): moves and trims snap to strips’ ends and the playhead', { key: t('Shift+Tab', null, 'key') })}
            onclick={() => (space.snap = !space.snap)}
        />
        <HeaderToggles
            toolbar={{ shown: space.toolbar, onclick: () => (space.toolbar = !space.toolbar) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="se">
    {#if space.toolbar}
        <EditorToolbar {area} width="8.5rem" label={t('Video Sequencer toolbar')}>
            <SequencerToolbar {editing} />
        </EditorToolbar>
    {/if}
    <div class="se-body" bind:this={body}>
        {#if !space.path}
            <div class="se-empty">
                <EmptyState icon="lucide:film" title={t('No sequence open')} description={tip('Open an .otio sequence or make a new one, then drop video, sound and pictures onto its channels from a File Browser.')}>
                    {#snippet actions()}
                        <Button size="sm" icon="lucide:folder-open" onclick={() => openSequenceFile(editing)}>{t('Open…')}</Button>
                        <Button size="sm" variant="outline" icon="lucide:plus" onclick={() => newSequenceFile(editing)}>{t('New…')}</Button>
                    {/snippet}
                </EmptyState>
            </div>
        {:else if sq.error}
            <div class="se-empty">
                <EmptyState icon="lucide:film" title={t('It can’t be read')} description={sq.error} />
            </div>
        {:else if sq.info}
            {#if shows.preview && sq.doc}
                <div class="se-preview" style:flex-grow={shows.channels ? space.preview : 1}>
                    <SequencePreview {sq} media={sq.doc.media} {look} bind:canvas={preview_canvas} ondrawn={() => drawn++} oncontextmenu={(e) => { e.preventDefault(); openContextMenu(e.clientX, e.clientY, playbackMenu(editing), t('Playback')); }} />
                </div>
            {/if}
            {#if shows.preview && shows.channels}
                <div
                    class="se-split"
                    role="separator"
                    aria-orientation="horizontal"
                    aria-label={t('Between the Preview and the channels')}
                    onpointerdown={(e) => { splitting = true; (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId); }}
                ></div>
            {/if}
            {#if shows.channels}
                <div class="se-channels" style:flex-grow={shows.preview ? 1 - space.preview : 1}>
                    <StripTimeline {sq} {view} ondrop={(paths, frame, channel, trim) => addFiles(editing, paths, frame, channel, 'file', trim)} oncontext={context} />
                </div>
            {/if}
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'strip', label: t('Strip'), icon: 'lucide:rectangle-horizontal' }, { value: 'sequence', label: t('Sequence'), icon: 'lucide:film' }, { value: 'scopes', label: t('Scopes'), icon: 'lucide:chart-column' }]} tab={space.tab} ontab={(v) => (space.tab = v)} onclose={() => (space.sidebar = false)} width="16rem">
            {#if space.tab === 'scopes'}
                <ScopesPanel source={() => (shows.preview ? preview_canvas ?? null : null)} {drawn} settings={VIEW_DEFAULTS} empty={t('Scopes show the Preview’s frame, while the Preview is shown.')} />
            {:else}
                <SequencerSidebar {sq} {editing} />
            {/if}
        </EditorSidebar>
    {/if}
</div>

<AreaFooter {area}>
    {#snippet centre()}
        <PlaybackButtons player={sq.player} {keys} disabled={!sq.info} />
    {/snippet}
    {#snippet right()}
        <div class="se-frame">
            <NumberField compact integer label={t('Frame')} min={1} value={sq.player.frame + 1} disabled={!sq.info} onchange={(v) => sq.player.toFrame(v - 1)} />
        </div>
    {/snippet}
</AreaFooter>

{#if renderAsk.area === area.id && space.path}
    <RenderDialog {space} path={space.path} />
{/if}


<style>

    .se {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .se-body {
        position:       relative;
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

    .se-preview,
    .se-channels {
        display:    flex;
        flex-basis: 0;
        min-height: 0;
    }

    .se-split {
        flex:       none;
        height:     0.3rem;
        background: var(--colour-border-default);
        cursor:     ns-resize;
    }

    .se-empty {
        position:        absolute;
        inset:           0;
        display:         flex;
        align-items:     safe center;
        justify-content: safe center;
        padding:         var(--space-xl);
        overflow:        auto;
    }

    .se-frame { width: 6.5rem; }

</style>
