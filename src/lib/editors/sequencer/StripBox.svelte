<!-- A strip in the Sequencer's channels (docs/editors/sequencer.md#the-channels): coloured by its
     kind, named, its handles at either end when there's room, a sound's waveform or a MIDI file's
     notes, and a movie's or
     picture's thumbnails when `thumbs` says the channels are tall enough. Pressed and dragged
     through `timeline-view.svelte.ts`. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { baseName } from '../files/files.svelte.ts';
    import type { Sequencer } from './sequencer.svelte.ts';
    import StripFrames from './StripFrames.svelte';
    import StripNotes from './StripNotes.svelte';
    import { isMidiPath, type Strip } from './strips.ts';
    import StripWave from './StripWave.svelte';
    import type { Drawn, TimelineView } from './timeline-view.svelte.ts';
    import { waveSpan } from './waveform.ts';

    interface Props {
        sq:        Sequencer;
        view:      TimelineView;
        d:         Drawn;
        /** Movies and pictures drawn with their frames. */
        thumbs:    boolean;
        oncontext: (e: MouseEvent, strip: Strip) => void;
    }

    let { sq, view, d, thumbs, oncontext }: Props = $props();

    const s = $derived(d.strip);
    const space = $derived(sq.space);
    const rate = $derived(sq.info?.frame_rate ?? 0);
    const wide = $derived(d.length * space.zoom > 24);
    const wave = $derived(s.kind === 'sound' && s.source ? waveSpan(view.x(d.start), d.length, d.offset, space.zoom, rate, view.width) : null);
    const midi = $derived(!!s.source && isMidiPath(s.source));
    const frames = $derived(thumbs && (s.kind === 'movie' || s.kind === 'image') && !!s.source);
    const label = $derived(s.name || (s.source ? baseName(s.source) : s.colour));
    const kind = $derived({ movie: t('Movie'), sound: t('Sound'), image: t('Image'), colour: t('Colour') }[s.kind]);

</script>

<div
    class="st-strip is-{s.kind}"
    class:is-selected={sq.picked.has(s.id)}
    class:is-active={space.active === s.id}
    class:is-muted={s.mute}
    class:is-moving={d.moving}
    class:is-shuffled={d.shuffles}
    class:has-frames={frames}
    style:left="{view.x(d.start)}px"
    style:width="{Math.max(2, d.length * space.zoom)}px"
    style:--strip-colour={s.kind === 'colour' ? s.colour : undefined}
    data-id={s.id}
    role="button"
    tabindex="-1"
    aria-label={t('{kind} strip {name}', { kind, name: label })}
    data-tooltip={tip('{name}: frames {start} to {end}', { name: label, start: d.start + 1, end: d.start + d.length })}
    onpointerdown={(e) => view.pressStrip(e, s, 'body')}
    oncontextmenu={(e) => oncontext(e, s)}
>
    {#if wave && s.source && midi}<StripNotes source={s.source} span={wave} tempo={sq.info?.tempo || 120} />
    {:else if wave && s.source}<StripWave source={s.source} span={wave} volume={s.volume} />{/if}
    {#if frames && s.source}<StripFrames source={s.source} still={s.kind === 'image'} x={view.x(d.start)} lane={view.width} length={d.length} offset={d.offset} zoom={space.zoom} {rate} />{/if}
    {#if wide}
        <div class="st-handle is-start" role="presentation" onpointerdown={(e) => view.pressStrip(e, s, 'start')}></div>
        <div class="st-name" translate="no">{label}</div>
        {#if s.link}<div class="st-linked" aria-hidden="true">⛓</div>{/if}
        <div class="st-handle is-end" role="presentation" onpointerdown={(e) => view.pressStrip(e, s, 'end')}></div>
    {/if}
</div>


<style>

    .st-strip {
        --strip-colour: var(--colour-chart-1);
        position:      absolute;
        top:           0.15rem;
        bottom:        0.15rem;
        display:       flex;
        align-items:   center;
        min-width:     2px;
        overflow:      hidden;
        border:        var(--border-width-sm) solid color-mix(in srgb, var(--strip-colour) 60%, #000);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--strip-colour) 70%, var(--colour-bg-surface));
        color:         var(--colour-text-primary);
        cursor:        grab;
    }

    .st-strip.is-sound { --strip-colour: var(--colour-chart-2); }
    .st-strip.is-image { --strip-colour: var(--colour-chart-3); }
    .st-strip.is-muted { opacity: 0.45; }
    .st-strip.is-selected { border-color: var(--colour-text-primary); }
    .st-strip.is-active { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-text-primary); }
    .st-strip.is-moving { opacity: 0.8; }
    .st-strip.is-shuffled { border-style: dashed; }

    /* The name over the thumbnails, at the top as Blender's, on the strip's colour. */
    .st-strip.has-frames { align-items: flex-start; }

    .st-strip.has-frames .st-name {
        flex:          none;
        max-width:     100%;
        border-radius: 0 0 var(--radius-sm) 0; /* physical: the corner by the strip's start, which frames run left to right from */
        background:    color-mix(in srgb, var(--strip-colour) 70%, var(--colour-bg-surface));
    }

    .st-name {
        position:      relative;
        flex:          1;
        min-width:     0;
        padding-inline: 0.5rem;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .st-linked {
        position:  relative;
        flex:      none;
        padding-inline-end: 0.5rem;
        opacity:   0.6;
        font-size: var(--font-size-xs);
    }

    .st-handle {
        position: absolute;
        top:      0;
        bottom:   0;
        width:    0.4rem;
        cursor:   ew-resize;
    }

    .st-handle.is-start { left: 0; /* physical: frames run left to right */ }
    .st-handle.is-end { right: 0; /* physical: frames run left to right */ }
    .st-strip:hover .st-handle,
    .st-strip.is-selected .st-handle { background: color-mix(in srgb, var(--colour-text-primary) 25%, transparent); }

    :global(.st.is-blade) .st-strip,
    :global(.st.is-blade) .st-handle { cursor: crosshair; }

</style>
