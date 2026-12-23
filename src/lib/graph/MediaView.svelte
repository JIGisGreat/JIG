<!-- Media played where its value is shown (ValueView.svelte): a Preview, Run to Here's outputs,
     the results (docs/nodes/media/recipes.md#playing-media). The engine says how: the file as it
     is, when the browser plays it, or a proxy it makes in the cache, its progress shown until it's
     ready. The Media Player's `playback.ts` asks and follows it. Its right-click opens it in a
     Video Player (`media.svelte.ts`). -->
<script lang="ts">

    import AudioPlayer from '#lib/components/AudioPlayer.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import VideoPlayer from '#lib/components/VideoPlayer.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { followPlayback, playbackUrl, type Playback } from '#lib/editors/video/playback.ts';
    import { mediaItems } from './media.svelte.ts';

    interface Props {
        value: unknown;
    }

    let { value }: Props = $props();

    let playback = $state<Playback | null>(null);
    let error = $state('');

    const key = $derived(JSON.stringify(value ?? null));
    const src = $derived(playback?.ready ? playbackUrl(playback) : '');

    $effect(() => {
        const given = key;
        playback = null;
        error = '';
        return followPlayback(JSON.parse(given), 0, (p, e) => { playback = p; error = e; });
    });

    function context(e: MouseEvent) {
        e.preventDefault();
        e.stopPropagation();
        openContextMenu(e.clientX, e.clientY, mediaItems(value), t('Media'));
    }

</script>

<div class="mv" role="presentation" oncontextmenu={context}>
    {#if error}
        <span class="mv-note">{error}</span>
    {:else if !playback}
        <ProgressBar indeterminate aria_label={t('Reading the media…')} />
    {:else if !playback.ready}
        <ProgressBar value={Math.round((playback.progress ?? 0) * 100)} show_value label={t('Making a proxy to play…')} />
    {:else if playback.video}
        <VideoPlayer {src} ratio={playback.width && playback.height ? playback.width / playback.height : '16:9'} />
    {:else}
        <AudioPlayer {src} />
    {/if}
</div>

<style>

    .mv {
        min-width: 0;
        cursor:    default;
    }

    .mv-note { color: var(--colour-text-tertiary); }

</style>
