<!-- The Sequencer's channels (docs/editors/sequencer.md#the-channels): the ruler along the top
     (in frames, seconds or steps, the markers, a press scrubs), then the video channels, V1 just above the
     divider and the higher going up, and the audio channels, A1 just below it and the higher
     going down, as most video editors draw them; each section scrolls on its own and the
     divider is dragged. Strips are drawn only in view, coloured by kind, with their handles and
     cross-dissolves (a press on one's upper half chooses it), a sound's waveform, and a movie's
     or picture's thumbnails once the channels are tall enough; the playhead runs down them all, and with the Blade a line where it would
     cut. Gestures are `timeline-view.svelte.ts`'s;
     files dropped from a File Browser are added where they land, and a Media Player's clip trimmed
     to its In and Out. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { FILE_DRAG_TYPE } from '../files/files.svelte.ts';
    import { CLIP_DRAG_TYPE } from '../video/video-space.svelte.ts';
    import type { ClipTrim } from '../video/video-time.ts';
    import type { Sequencer } from './sequencer.svelte.ts';
    import { isPicture, type Strip } from './strips.ts';
    import { THUMBNAIL_CHANNEL } from './sequencer-space.svelte.ts';
    import StripBox from './StripBox.svelte';
    import { rowKey, type TimelineView } from './timeline-view.svelte.ts';
    import TimelineRuler from './TimelineRuler.svelte';

    interface Props {
        sq:     Sequencer;
        view:   TimelineView;
        /** Files dropped at a frame, in a channel; a Media Player's clip with its In and Out. */
        ondrop:    (paths: string[], frame: number, channel: number, trim?: ClipTrim) => void;
        /** A strip's or a cross-dissolve's right-click, or the lanes' with neither. */
        oncontext: (e: MouseEvent, strip: Strip | null, transition: boolean) => void;
    }

    let { sq, view, ondrop, oncontext }: Props = $props();

    let root = $state<HTMLDivElement>();
    $effect(() => { view.root = root; });

    const space = $derived(sq.space);
    const info = $derived(sq.info);
    /** Rows drawn in each section: two past the highest used, at least four. */
    const rows = (used: number) => Array.from({ length: Math.min(128, Math.max(4, used + 2)) }, (_, i) => i + 1);
    const video = $derived(rows(info?.video_channels ?? 0));
    const audio = $derived(rows(info?.audio_channels ?? 0));

    /** Each row's cross-dissolves: where they start and how long, in frames, and their name,
        worked out only when the sequence changes. */
    const dissolves = $derived.by(() => {
        const out = new Map<string, { id: string; from: number; length: number; name: string }[]>();
        if (!info) return out;
        const byId = new Map(info.strips.map((s) => [s.id, s]));
        for (const tr of info.transitions) {
            const a = byId.get(tr.a);
            if (!a) continue;
            const key = rowKey(isPicture(a), a.channel);
            const n = tr.length;
            const x = { id: tr.id, from: a.end - tr.before, length: n, name: isPicture(a) ? t('Cross-dissolve, {n} frames', { n }) : t('Crossfade, {n} frames', { n }) };
            const row = out.get(key);
            if (row) row.push(x);
            else out.set(key, [x]);
        }
        return out;
    });

    /** A row's cross-dissolves in view, the same objects, so zooming redraws only their places. */
    const shownDissolves = (key: string) => {
        const { from, to } = view.view;
        return (dissolves.get(key) ?? []).filter((x) => x.from + x.length >= from && x.from <= to);
    };

    /** Movies and pictures drawn with their frames: Thumbnails on and the channels tall enough. */
    const thumbs = $derived(space.thumbnails && space.channel >= THUMBNAIL_CHANNEL);

    const px = (frame: number) => `${view.x(frame)}px`;

    // ── Pointer ──────────────────────────────────────────────────────────────

    function pointermove(e: PointerEvent) {
        view.moveTo(e);
        if (dividing) divide(e);
    }

    function pointerup(e: PointerEvent) {
        dividing = false;
        if (view.drag && !(view.drag.kind === 'move' && view.drag.grab)) view.release(e);
    }

    /** While G moves strips, a click puts them down and a right-click puts them back. */
    function pointerdowncapture(e: PointerEvent) {
        if (view.drag?.kind !== 'move' || !view.drag.grab) return;
        e.stopPropagation();
        e.preventDefault();
        if (e.button === 0) view.release(e);
        else view.cancel();
    }

    function context(e: MouseEvent, s: Strip | null, transition?: string) {
        e.preventDefault();
        e.stopPropagation();
        if (view.cancel()) return;
        if (s && !sq.picked.has(s.id)) sq.select([s.id]);
        if (transition) sq.chooseTransition(transition);
        oncontext(e, s, !!transition);
    }

    // ── The divider ──────────────────────────────────────────────────────────

    let dividing = false;

    function divide(e: PointerEvent) {
        const box = root?.querySelector('.st-sections')?.getBoundingClientRect();
        if (box?.height) space.split = Math.min(0.9, Math.max(0.1, (e.clientY - box.top) / box.height));
    }

    // ── Dropping files ───────────────────────────────────────────────────────

    let dropping = $state<{ x: number } | null>(null);

    function dragover(e: DragEvent) {
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
        view.pointer = { x: e.clientX, y: e.clientY };
        dropping = { x: view.x(Math.max(0, Math.round(view.frameAt(e.clientX)))) };
    }

    function drop(e: DragEvent) {
        dropping = null;
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        const paths = JSON.parse(e.dataTransfer.getData(FILE_DRAG_TYPE) || '[]') as string[];
        const row = (e.target as HTMLElement).closest<HTMLElement>('[data-channel]');
        const clip = e.dataTransfer.getData(CLIP_DRAG_TYPE);
        ondrop(paths, Math.max(0, Math.round(view.frameAt(e.clientX))), Number(row?.dataset.channel ?? 1), clip ? (JSON.parse(clip) as ClipTrim) : undefined);
    }

    const box = $derived(view.drag?.kind === 'box' && view.drag.started ? view.drag : null);
    const rootBox = $derived(box && root ? root.getBoundingClientRect() : null);

</script>

<svelte:window onpointermove={pointermove} onpointerup={pointerup} />

{#snippet row(picture: boolean, channel: number)}
    {@const key = rowKey(picture, channel)}
    <div class="st-row" data-section={picture ? 'video' : 'audio'} data-channel={channel}>
        <div class="st-label">{key}</div>
        <div class="st-lane" role="presentation" onpointerdown={(e) => view.pressLane(e)} oncontextmenu={(e) => context(e, null)}>
            {#each view.rows.get(key) ?? [] as d (d.strip.id)}
                <StripBox {sq} {view} {d} {thumbs} oncontext={context} />
            {/each}
            {#each shownDissolves(key) as x (x.id)}
                <div class="st-dissolve" class:is-selected={space.transition === x.id} style:left={px(x.from)} style:width="{x.length * space.zoom}px">
                    <div
                        class="st-dissolve-grip"
                        role="button"
                        tabindex="-1"
                        aria-label={x.name}
                        data-tooltip={x.name}
                        onpointerdown={(e) => view.pressTransition(e, x.id)}
                        oncontextmenu={(e) => context(e, null, x.id)}
                    ></div>
                </div>
            {/each}
        </div>
    </div>
{/snippet}

<div
    class="st"
    class:is-blade={space.tool === 'blade'}
    style:--st-row="{space.channel}rem"
    bind:this={root}
    dir="ltr"
    role="presentation"
    onwheel={(e) => view.wheel(e)}
    onpointerdowncapture={pointerdowncapture}
    ondragover={dragover}
    ondragleave={() => (dropping = null)}
    ondrop={drop}
>
    <TimelineRuler {sq} {view} />

    <div class="st-sections">
        <div class="st-section is-video" style:flex-grow={space.split}>
            {#each video as c (c)}{@render row(true, c)}{/each}
        </div>
        <div
            class="st-divider"
            role="separator"
            aria-orientation="horizontal"
            aria-label={t('Between the video and audio channels')}
            onpointerdown={(e) => { dividing = true; (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId); }}
        ></div>
        <div class="st-section is-audio" style:flex-grow={1 - space.split}>
            {#each audio as c (c)}{@render row(false, c)}{/each}
        </div>
    </div>

    {#if info}
        <div class="st-outside" style:left="var(--st-gutter)" style:width="max(0px, {px(info.start)})"></div>
        <div class="st-outside" style:left="calc(var(--st-gutter) + max(0px, {px(Math.max(info.end, info.start))}))" style:right="0"></div>
    {/if}
    <div class="st-playhead" style:transform="translateX({px(sq.player.frame)})"></div>
    {#if dropping}
        <div class="st-drop" style:left="calc(var(--st-gutter) + {dropping.x}px)"></div>
    {/if}
    {#if view.blade !== null}
        <div class="st-drop st-blade" style:left="calc(var(--st-gutter) + {px(view.blade)})"></div>
    {/if}
    {#if box && rootBox}
        <div
            class="st-box"
            style:left="{Math.min(box.x0, box.x1) - rootBox.left}px"
            style:top="{Math.min(box.y0, box.y1) - rootBox.top}px"
            style:width="{Math.abs(box.x1 - box.x0)}px"
            style:height="{Math.abs(box.y1 - box.y0)}px"
        ></div>
    {/if}
</div>


<style>

    .st {
        --st-gutter: 2.5rem;
        --st-row:    1.75rem;
        position:       relative;
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
        overflow:       hidden;
        /* None of its own: the area's background shows behind the channels
         * (docs/editors/window/backgrounds.md). */
        user-select:    none;
        font-size:      var(--font-size-xs);
    }

    .st-label {
        flex:          none;
        width:         var(--st-gutter);
        padding-inline: var(--space-xs);
        color:         var(--colour-text-secondary);
        line-height:   var(--st-row);
        border-inline-end: var(--border-width-sm) solid var(--colour-border-default);
        background:    var(--colour-bg-surface);
    }

    .st-sections {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
    }

    .st-section {
        display:    flex;
        flex-basis: 0;
        min-height: 0;
        overflow-y: auto;
        scrollbar-width: thin;
    }

    /* V1 at the bottom, by the divider, and scrolled there to start with. */
    .st-section.is-video { flex-direction: column-reverse; }
    .st-section.is-audio { flex-direction: column; }

    .st-divider {
        flex:       none;
        height:     0.3rem;
        background: var(--colour-border-default);
        cursor:     ns-resize;
    }

    .st-row {
        display:       flex;
        flex:          none;
        height:        var(--st-row);
        border-bottom: var(--border-width-sm) solid color-mix(in srgb, var(--colour-border-default) 50%, transparent);
    }

    .st-lane {
        position: relative;
        flex:     1;
        overflow: hidden;
        contain:  strict;
    }

    .st-dissolve {
        position:   absolute;
        top:        0.15rem;
        bottom:     0.15rem;
        background: linear-gradient(to top right, transparent calc(50% - 1px), var(--colour-text-primary) 50%, transparent calc(50% + 1px));
        border:     var(--border-width-sm) dashed var(--colour-text-primary);
        pointer-events: none;
    }

    .st-dissolve.is-selected {
        border:     var(--border-width-md) solid var(--colour-accent);
        background-color: color-mix(in srgb, var(--colour-accent) 20%, transparent);
    }

    /* Its upper half chooses it; the lower is left to the strips' handles at the cut. */
    .st-dissolve-grip {
        position:       absolute;
        top:            0;
        bottom:         50%;
        inset-inline:   0;
        cursor:         pointer;
        pointer-events: auto;
    }

    .st.is-blade .st-dissolve-grip { pointer-events: none; }

    .st-outside {
        position:       absolute;
        top:            1.5rem;
        bottom:         0;
        background:     color-mix(in srgb, #000 18%, transparent);
        pointer-events: none;
    }

    .st-playhead {
        left:        var(--st-gutter); /* physical: frames run left to right */
        will-change: transform;
    }

    .st-playhead,
    .st-drop {
        position:       absolute;
        top:            0;
        bottom:         0;
        width:          var(--border-width-md);
        background:     var(--colour-accent);
        pointer-events: none;
    }

    .st-drop { background: var(--colour-text-primary); }

    .st-blade {
        top:   1.5rem;
        width: var(--border-width-sm);
    }

    .st-box {
        position:       absolute;
        border:         var(--border-width-sm) dashed var(--colour-text-primary);
        background:     color-mix(in srgb, var(--colour-accent) 15%, transparent);
        pointer-events: none;
    }

</style>
