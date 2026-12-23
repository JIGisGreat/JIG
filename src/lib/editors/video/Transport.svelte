<!-- The Media Player's transport (docs/editors/video-player.md#playing), along the bottom of its
     body: a scrub bar over the media's length, then Blender's Timeline's playback buttons (the
     start, a frame back, play, a frame on, the end), the frame, from 1, typed or dragged, the
     timecode and length, In and Out with the clip to drag onto a sequence (`clip-marks.ts`), and
     how it plays: Loop, Speed, and Volume with Mute. -->
<script lang="ts">

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import ScrubBar from '#lib/components/ScrubBar.svelte';
    import Slider from '#lib/components/Slider.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { mark } from './clip-marks.ts';
    import type { Player } from './player.svelte.ts';
    import { videoSpace } from './video-space.svelte.ts';
    import { frameAt, marked, timecode } from './video-time.ts';

    interface Props {
        area:   AreaLeaf;
        player: Player;
        disabled?: boolean;
        /** Whether there's a file to drag onto a sequence or add to one. */
        clip?:     boolean;
        ondrag?:   (e: DragEvent) => void;
        onadd?:    () => void;
    }

    let { area, player, disabled = false, clip = false, ondrag, onadd }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = videoSpace(area);

    /** Playing again when a scrub ends, if it was. */
    let resume = false;

    const SPEEDS = [0.25, 0.5, 1, 1.5, 2];
    const times = (n: number) => t('{n}×', { n: n.toLocaleString(locale()) }, 'speed');

    const speed_items = () => SPEEDS.map((n) => ({
        id: String(n), label: times(n), checked: space.speed === n, onclick: () => { space.speed = n; }
    }));

    function scrub(on: boolean) {
        if (on) {
            resume = player.playing;
            player.pause();
        } else if (resume) player.toggle();
    }

    const has_marks = $derived(space.mark_in !== null || space.mark_out !== null);
    const span = $derived(marked(space.mark_in, space.mark_out, player.frames));
    const range = $derived<[number, number] | null>(has_marks ? [span[0] / player.rate, (span[1] + 1) / player.rate] : null);

    function clip_key(e: KeyboardEvent) {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        e.preventDefault();
        e.stopPropagation();
        onadd?.();
    }

    const frame_text = (time: number) => t('Frame {frame}, {timecode}', { frame: frameAt(time, player.rate) + 1, timecode: timecode(time, player.rate) });

</script>

<div class="vt">
    <ScrubBar
        value={player.time}
        max={player.duration}
        step={1 / player.rate}
        loaded={player.loaded}
        {range}
        aria_label={t('Position')}
        value_text={frame_text}
        {disabled}
        onseek={(time) => player.seek(time)}
        onscrub={scrub}
    />
    <div class="vt-row">
        <div class="vt-group">
            <Button size="xs" compact variant="ghost" icon="lucide:skip-back" {disabled} tooltip={tip('Jump to Start ({key})', { key: t('Shift+Left', null, 'key') })} onclick={() => player.toStart()} />
            <Button size="xs" compact variant="ghost" icon="lucide:step-back" {disabled} tooltip={tip('Previous Frame ({key})', { key: t('Left', null, 'key') })} onclick={() => player.step(-1)} />
            <Button
                size="xs" compact
                variant={player.playing ? 'solid' : 'ghost'}
                icon={player.playing ? 'lucide:pause' : 'lucide:play'}
                {disabled}
                tooltip={player.playing ? tip('Pause ({key})', { key: t('Space', null, 'key') }) : tip('Play ({key})', { key: t('Space', null, 'key') })}
                onclick={() => player.toggle()}
            />
            <Button size="xs" compact variant="ghost" icon="lucide:step-forward" {disabled} tooltip={tip('Next Frame ({key})', { key: t('Right', null, 'key') })} onclick={() => player.step(1)} />
            <Button size="xs" compact variant="ghost" icon="lucide:skip-forward" {disabled} tooltip={tip('Jump to End ({key})', { key: t('Shift+Right', null, 'key') })} onclick={() => player.toEnd()} />
        </div>
        <div class="vt-frame">
            <NumberField
                compact integer
                label={t('Frame')}
                value={player.frame + 1}
                min={1}
                max={player.frames}
                {disabled}
                onchange={(n) => player.toFrame(n - 1)}
            />
        </div>
        <div class="vt-time" translate="no">
            {timecode(player.time, player.rate)} / {timecode(player.duration, player.rate)}
        </div>
        <div class="vt-group vt-end">
            <Button size="xs" compact variant={space.mark_in !== null ? 'solid' : 'ghost'} icon="lucide:arrow-right-from-line" {disabled} tooltip={tip('Set In ({key})', { key: t('I', null, 'key') })} onclick={() => mark(space, 'in', player.frame)} />
            <Button size="xs" compact variant={space.mark_out !== null ? 'solid' : 'ghost'} icon="lucide:arrow-right-to-line" {disabled} tooltip={tip('Set Out ({key})', { key: t('O', null, 'key') })} onclick={() => mark(space, 'out', player.frame)} />
            {#if clip && !disabled}
                <div
                    class="vt-clip"
                    role="button"
                    tabindex="0"
                    draggable="true"
                    aria-label={t('Clip, {frames} frames: drag onto a sequence, or press to add it', { frames: span[1] - span[0] + 1 })}
                    data-tooltip={tip('Drag onto a Video Sequencer’s channels to add the clip from In to Out, or click to add it at the playhead of the sequence used last')}
                    ondragstart={ondrag}
                    onclick={onadd}
                    onkeydown={clip_key}
                >
                    <Icon icon="lucide:grip-vertical" size="var(--size-xs)" />
                    <span translate="no">{timecode((span[1] - span[0] + 1) / player.rate, player.rate)}</span>
                </div>
            {/if}
        </div>
        <div class="vt-group">
            <Button
                size="xs" compact
                variant={space.loop ? 'solid' : 'ghost'}
                icon="lucide:repeat"
                aria_label={t('Loop')}
                tooltip={tip('Loop: play from the start again at the end')}
                onclick={() => (space.loop = !space.loop)}
            />
            <MenuButton size="xs" compact label={times(space.speed)} aria_label={t('Speed: {speed}', { speed: times(space.speed) })} tooltip={tip('Speed')} heading={t('Speed')} items={speed_items} />
            <Button
                size="xs" compact variant="ghost"
                icon={space.muted || space.volume === 0 ? 'lucide:volume-x' : space.volume < 0.5 ? 'lucide:volume-1' : 'lucide:volume-2'}
                aria_label={space.muted ? t('Unmute') : t('Mute')}
                tooltip={space.muted ? tip('Unmute') : tip('Mute')}
                onclick={() => (space.muted = !space.muted)}
            />
            <div class="vt-volume">
                <Slider compact value={Math.round(space.volume * 100)} min={0} max={100} aria_label={t('Volume')} tooltip={tip('Volume')} onchange={(v) => { space.volume = v / 100; space.muted = false; }} />
            </div>
        </div>
    </div>
</div>

<style>

    .vt {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        padding:        var(--space-3xs) var(--space-sm) var(--space-xs);
        border-top:     var(--border-width-sm) solid var(--colour-border-default);
        background:     var(--colour-bg-surface);
    }

    .vt-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
        min-width:   0;
        overflow:    hidden;
    }

    .vt-group {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        flex-shrink: 0;
    }

    .vt-end { margin-inline-start: auto; }

    .vt-frame {
        width:       7rem;
        flex-shrink: 0;
    }

    .vt-time {
        color:       var(--colour-text-secondary);
        font-family: var(--font-family-mono);
        font-size:   var(--font-size-xs);
        white-space: nowrap;
        overflow:    hidden;
        text-overflow: ellipsis;
    }

    .vt-volume { width: 5rem; }

    .vt-clip {
        display:       flex;
        align-items:   center;
        gap:           var(--space-3xs);
        height:        var(--control-compact-height);
        padding-inline: var(--space-2xs);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-secondary);
        font-family:   var(--font-family-mono);
        font-size:     var(--font-size-xs);
        white-space:   nowrap;
        cursor:        grab;
        outline:       none;
    }

    .vt-clip:hover { color: var(--colour-text-primary); border-color: var(--colour-border-strong); }
    .vt-clip:focus-visible { box-shadow: var(--shadow-focus-ring); }

</style>
