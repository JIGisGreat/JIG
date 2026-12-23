<!-- A transport (docs/editors/timeline.md#layout), Blender's Timeline's: Jump to Start, Jump to the
     cut before, Play or Pause, Jump to the cut after, Jump to End, over a sequence's clock. Audio
     and animation take it too (F41). -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { SequencePlayer } from '../sequencer/sequence-player.svelte.ts';

    interface Props {
        player:    SequencePlayer;
        /** The frames the jumps between keys go to: a sequence's cuts. */
        keys:      number[];
        disabled?: boolean;
    }

    let { player, keys, disabled = false }: Props = $props();

</script>

<div class="pb" role="group" aria-label={t('Playback')}>
    <Button size="xs" compact variant="ghost" icon="lucide:skip-back" {disabled} tooltip={tip('Jump to Start ({key})', { key: t('Shift+Left', null, 'key') })} onclick={() => player.toStart()} />
    <Button size="xs" compact variant="ghost" icon="lucide:chevrons-left" disabled={disabled || !keys.length} tooltip={tip('Previous Cut ({key})', { key: t('Down', null, 'key') })} onclick={() => player.jump(keys, -1)} />
    <Button size="xs" compact variant={player.playing ? 'solid' : 'ghost'} icon={player.playing ? 'lucide:pause' : 'lucide:play'} {disabled} aria_label={player.playing ? t('Pause') : t('Play')} tooltip={tip('Play or pause ({key})', { key: t('Space', null, 'key') })} onclick={() => player.toggle()} />
    <Button size="xs" compact variant="ghost" icon="lucide:chevrons-right" disabled={disabled || !keys.length} tooltip={tip('Next Cut ({key})', { key: t('Up', null, 'key') })} onclick={() => player.jump(keys, 1)} />
    <Button size="xs" compact variant="ghost" icon="lucide:skip-forward" {disabled} tooltip={tip('Jump to End ({key})', { key: t('Shift+Right', null, 'key') })} onclick={() => player.toEnd()} />
</div>


<style>

    .pb {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

</style>
