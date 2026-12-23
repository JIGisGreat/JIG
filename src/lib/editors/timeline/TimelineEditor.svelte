<!-- The Timeline (docs/editors/timeline.md), Blender's: the sequence the Video Sequencer used last
     shows, or the one pinned here, with its range, its markers and the frame played to, which
     every area showing the sequence shares (`../sequencer/open-sequence.svelte.ts`), so Space
     here plays each of its Previews; the transport and Frame in its footer, as Blender's Playback
     Controls. State and gestures are `timeline.svelte.ts`'s, menus
     `timeline-menus.ts`'s, the body `TimelineBody.svelte`. -->
<script lang="ts">

    import { typing } from '#lib/app/undo.svelte.ts';
    import { untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaFooter from '#lib/app/AreaFooter.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { watchShown } from '#lib/app/watched.ts';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import EmptyState from '#lib/components/EmptyState.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import { chooseFile } from '../files/file-dialog.svelte.ts';
    import { baseName, parent } from '../files/files.svelte.ts';
    import { addMarker, changeSequence } from '../sequencer/sequence-edits.ts';
    import { SEQUENCE_EXTENSION } from '../sequencer/sequencer-space.svelte.ts';
    import { cuts, type Marker } from '../sequencer/strips.ts';
    import PlaybackButtons from './PlaybackButtons.svelte';
    import { toggleSeconds } from './time-items.ts';
    import { Timeline } from './timeline.svelte.ts';
    import TimelineBody from './TimelineBody.svelte';
    import { browseMenu, keep, markerMenu, playbackMenu, removeChosen, rename, setRange, viewMenu } from './timeline-menus.ts';
    import TimelineSidebar from './TimelineSidebar.svelte';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const tl = new Timeline(area);
    const space = tl.space;

    $effect(() => tl.attach());
    $effect(() => {
        const info = tl.info;
        untrack(() => tl.prune(info));
    });
    $effect(() => watchShown(tl.path ? [tl.path] : []));

    const keys = $derived(cuts(tl.info?.strips ?? []));

    function open() {
        chooseFile({
            title: t('Open Sequence'), action: t('Open'), action_icon: 'lucide:folder-open', mode: 'open',
            extensions: [SEQUENCE_EXTENSION], start: (tl.path && parent(tl.path)) || undefined,
            onpick: (path) => keep(tl, path)
        });
    }

    /** The pin: keep the sequence shown here, or follow the Video Sequencer used last again. */
    function pin() {
        space.pinned = !space.pinned;
    }

    function context(e: MouseEvent, m: Marker | null) {
        e.preventDefault();
        openContextMenu(e.clientX, e.clientY, markerMenu(tl), m ? t('Marker') : t('Markers'));
    }

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || e.defaultPrevented || typing(e)) return;
        const ctrl = e.ctrlKey || e.metaKey;
        const key = e.key.toLowerCase();
        const p = tl.player;
        const grabbing = tl.drag?.kind === 'markers' && tl.drag.grab;
        if (grabbing && (e.key === 'Escape' || e.key === 'Enter')) {
            if (e.key === 'Enter') tl.release();
            else tl.cancel();
        }
        else if (e.key === 'Escape' && tl.cancel()) { /* a drag put back */ }
        else if (e.altKey && !ctrl && !e.shiftKey && key === 'o') open();
        else if (e.altKey && !ctrl && key === 'a') tl.selectNone();
        else if (ctrl && !e.altKey && !e.shiftKey && key === 't') toggleSeconds(space);
        else if (ctrl && !e.altKey && e.key === 'Home') setRange(tl, 'start');
        else if (ctrl && !e.altKey && e.key === 'End') setRange(tl, 'end');
        else if (ctrl || e.altKey) return;
        else if (e.shiftKey && e.key === 'Tab') space.snap = !space.snap;
        else if (e.key === ' ' && !e.shiftKey) p.toggle();
        else if (e.key === 'ArrowLeft') e.shiftKey ? p.toStart() : p.step(-1);
        else if (e.key === 'ArrowRight') e.shiftKey ? p.toEnd() : p.step(1);
        else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') p.jump(keys, e.key === 'ArrowUp' ? 1 : -1);
        else if (e.key === 'Home') tl.frameAll();
        else if (e.code === 'NumpadAdd') tl.zoomBy(1.25);
        else if (e.code === 'NumpadSubtract') tl.zoomBy(1 / 1.25);
        else if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
        else if (!tl.info) return;
        else if (key === 'm' && !e.shiftKey) void addMarker(tl, p.frame).then((id) => id && tl.select([id]));
        else if (key === 'a' && !e.shiftKey) tl.selectAll();
        else if (key === 'g' && !e.shiftKey) tl.grab();
        else if (e.key === 'F2') rename(tl);
        else if ((key === 'x' && !e.shiftKey) || e.key === 'Delete') removeChosen(tl);
        else return;
        e.preventDefault();
    }

    const range = (field: 'start' | 'end', v: number) => void changeSequence(tl, { [field]: field === 'start' ? v - 1 : v });

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [
    { id: 'view', label: t('View'), items: () => viewMenu(tl, area) },
    { id: 'marker', label: t('Marker'), items: () => markerMenu(tl) },
    { id: 'playback', label: t('Playback'), items: () => playbackMenu(tl) }
]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:film"
            noun={t('sequence')}
            heading={t('Sequences')}
            browser={() => browseMenu(tl)}
            name={tl.path ? (tl.info?.name || baseName(tl.path)) : undefined}
            tooltip={tl.path ?? undefined}
            onopen={open}
            open_title={tip('Open a sequence here')}
            pin={{ pinned: !!space.pinned, disabled: !tl.path && !space.pinned, onclick: pin, label: t('Keep this sequence here'), tooltip: space.pinned ? tip('Kept here: the Video Sequencer used last doesn’t change it') : tip('Keep this sequence here, whatever a Video Sequencer shows') }}
        />
    {/snippet}
    {#snippet right()}
        {#if tl.info}
            <div class="tle-field">
                <NumberField compact integer label={t('Start')} min={1} value={tl.info.start + 1} onchange={(v) => range('start', v)} />
            </div>
            <div class="tle-field">
                <NumberField compact integer label={t('End')} min={0} value={tl.info.end} onchange={(v) => range('end', v)} />
            </div>
        {/if}
        <Button
            size="xs" compact
            variant={space.snap ? 'solid' : 'ghost'}
            icon="lucide:magnet"
            aria_label={t('Snapping')}
            tooltip={tip('Snapping ({key}): markers snap to cuts, other markers and the playhead, and in steps everything to steps', { key: t('Shift+Tab', null, 'key') })}
            onclick={() => (space.snap = !space.snap)}
        />
        <HeaderToggles
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="tle">
    <div class="tle-body">
        {#if !tl.path}
            <div class="tle-empty">
                <EmptyState icon="lucide:clock" title={t('No sequence shown')} description={tip('A Timeline shows the sequence of the Video Sequencer used last, or one opened here.')}>
                    {#snippet actions()}
                        <Button size="sm" icon="lucide:folder-open" onclick={open}>{t('Open…')}</Button>
                    {/snippet}
                </EmptyState>
            </div>
        {:else if tl.doc?.error}
            <div class="tle-empty">
                <EmptyState icon="lucide:clock" title={t('It can’t be read')} description={tl.doc.error} />
            </div>
        {:else}
            <TimelineBody {tl} oncontext={context} />
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'marker', label: t('Marker'), icon: 'lucide:bookmark' }, { value: 'playback', label: t('Playback'), icon: 'lucide:play' }]} tab={space.tab} ontab={(v) => (space.tab = v)} onclose={() => (space.sidebar = false)} width="15rem">
            <TimelineSidebar {tl} />
        </EditorSidebar>
    {/if}
</div>

<AreaFooter {area}>
    {#snippet centre()}
        <PlaybackButtons player={tl.player} {keys} disabled={!tl.info} />
    {/snippet}
    {#snippet right()}
        <div class="tle-field">
            <NumberField compact integer label={t('Frame')} min={1} value={tl.player.frame + 1} disabled={!tl.info} onchange={(v) => tl.player.toFrame(v - 1)} />
        </div>
    {/snippet}
</AreaFooter>


<style>

    .tle {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .tle-body {
        position:       relative;
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

    .tle-empty {
        position:        absolute;
        inset:           0;
        display:         flex;
        align-items:     safe center;
        justify-content: safe center;
        padding:         var(--space-md);
        overflow:        auto;
    }

    .tle-field { width: 6.5rem; }

</style>
