<!-- The Timeline body's middle (docs/editors/timeline.md#the-body): a line down it at each of the
     ruler's ticks, and an overview of the sequence's strips, a thin bar each where it runs, the
     video channels used above the audio channels used, coloured by kind as the Video Sequencer's,
     a sound's with its waveform.
     A click on one selects it, and those linked, in every Video Sequencer showing the sequence and
     goes to its start. Only what's in view is drawn. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { baseName } from '../files/files.svelte.ts';
    import { selectInSequencers, sequencersShowing } from '../sequencer/sequencer-space.svelte.ts';
    import StripNotes from '../sequencer/StripNotes.svelte';
    import StripWave from '../sequencer/StripWave.svelte';
    import { isMidiPath, isPicture, withLinked, type Strip } from '../sequencer/strips.ts';
    import { waveSpan } from '../sequencer/waveform.ts';
    import { ticks } from './time-units.ts';
    import type { Timeline } from './timeline.svelte.ts';

    interface Props {
        tl: Timeline;
    }

    let { tl }: Props = $props();

    const px = (frame: number) => `${tl.x(frame)}px`;
    const lines = $derived(ticks(tl.view.from, tl.view.to, tl.space.zoom, tl.space.units, tl.clock));

    /** The channels used, top to bottom: video from the highest down, then audio from 1. */
    const rows = $derived.by(() => {
        const strips = tl.info?.strips ?? [];
        const used = (picture: boolean) => [...new Set(strips.filter((s) => isPicture(s) === picture).map((s) => s.channel))];
        return [
            ...used(true).sort((a, b) => b - a).map((channel) => ({ key: `v${channel}`, picture: true, channel })),
            ...used(false).sort((a, b) => a - b).map((channel) => ({ key: `a${channel}`, picture: false, channel }))
        ];
    });

    const shown = $derived.by(() => {
        const { from, to } = tl.view;
        return (tl.info?.strips ?? []).filter((s) => s.end >= from && s.start <= to);
    });

    const selected = $derived(new Set(tl.path ? sequencersShowing(tl.path).flatMap((s) => s.selected) : []));

    const label = (s: Strip) => s.name || (s.source ? baseName(s.source) : s.colour);

    function press(e: PointerEvent, s: Strip) {
        if (e.button !== 0 || !tl.path || !tl.info) return;
        e.stopPropagation();
        selectInSequencers(tl.path, [...withLinked(tl.info.strips, [s.id])], s.id);
        tl.player.pause();
        tl.player.toFrame(s.start);
    }

</script>

<div class="so" role="presentation">
    {#each lines as k (k.frame)}
        <div class="so-line" style:left={px(k.frame)}></div>
    {/each}
    <div class="so-rows">
        {#each rows as r, i (r.key)}
            <div class="so-row" class:is-audio-start={!r.picture && i > 0 && rows[i - 1].picture}>
                {#each shown.filter((s) => isPicture(s) === r.picture && s.channel === r.channel) as s (s.id)}
                    {@const wave = s.kind === 'sound' && s.source ? waveSpan(tl.x(s.start), s.length, s.offset, tl.space.zoom, tl.info?.frame_rate ?? 0, tl.width) : null}
                    <div
                        class="so-strip is-{s.kind}"
                        class:is-selected={selected.has(s.id)}
                        class:is-muted={s.mute}
                        role="button"
                        tabindex="-1"
                        aria-label={t('{name}, from frame {frame}', { name: label(s), frame: s.start + 1 })}
                        data-tooltip={tip('{name}, frames {from} to {to}: click to select it and go to its start', { name: label(s), from: s.start + 1, to: s.end })}
                        style:left={px(s.start)}
                        style:width="max(2px, {tl.x(s.end) - tl.x(s.start)}px)"
                        style:--strip-colour={s.kind === 'colour' ? s.colour : undefined}
                        onpointerdown={(e) => press(e, s)}
                    >
                        {#if wave && s.source && isMidiPath(s.source)}<StripNotes source={s.source} span={wave} tempo={tl.info?.tempo || 120} />
                        {:else if wave && s.source}<StripWave source={s.source} span={wave} volume={s.volume} />{/if}
                    </div>
                {/each}
            </div>
        {/each}
    </div>
</div>


<style>

    .so {
        position:       absolute;
        inset:          0;
        pointer-events: none;
    }

    .so-line {
        position:    absolute;
        top:         0;
        bottom:      0;
        border-left: var(--border-width-sm) solid color-mix(in srgb, var(--colour-border-default) 60%, transparent); /* physical: on its frame */
    }

    .so-rows {
        position:        absolute;
        inset:           0;
        display:         flex;
        flex-direction:  column;
        justify-content: center;
        gap:             0.15rem;
        padding-block:   0.3rem;
    }

    .so-row {
        position:   relative;
        flex:       0 1 0.5rem;
        min-height: 2px;
    }

    .so-row.is-audio-start { margin-top: 0.3rem; }

    .so-strip {
        --strip-colour: var(--colour-chart-1);
        position:       absolute;
        overflow:       hidden;
        top:            0;
        bottom:         0;
        border-radius:  var(--radius-sm);
        background:     color-mix(in srgb, var(--strip-colour) 75%, var(--colour-bg-surface));
        cursor:         pointer;
        pointer-events: auto;
    }

    .so-strip.is-sound { --strip-colour: var(--colour-chart-2); }
    .so-strip.is-image { --strip-colour: var(--colour-chart-3); }
    .so-strip.is-muted { opacity: 0.4; }
    .so-strip.is-selected { box-shadow: 0 0 0 var(--border-width-sm) var(--colour-text-primary); }

</style>
