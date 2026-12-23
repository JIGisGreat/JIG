<!-- The Media Player (docs/editors/video-player.md), Blender's Movie Clip Editor for playing: a
     file, a run's Media result picked in the header, or the Media a Preview showed last while it
     follows them. The engine says how the browser plays it (the file as it is, or a proxy it
     makes, its progress shown until it's ready); the body is `VideoCanvas.svelte` (the frames
     drawn through the view transform, zoom, pan, Sample), the playing `player.svelte.ts` with
     `Transport.svelte` along the bottom, In and Out `clip-marks.ts`, the sidebar's tabs
     `VideoSidebar.svelte` (Footage and Proxy) and `ScopesPanel.svelte` (Scopes), the menus
     `video-menus.ts`. Video and sound files dropped from a File Browser open here. -->
<script lang="ts">

    import { typing } from '#lib/app/undo.svelte.ts';
    import { untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { onDataChange } from '#lib/app/engine.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { watchShown } from '#lib/app/watched.ts';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import EmptyState from '#lib/components/EmptyState.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import ViewTransformPanel from '#lib/colour/ViewTransformPanel.svelte';
    import { chooseFile } from '../files/file-dialog.svelte.ts';
    import { baseName, parent, canShowInFileBrowser, showInFileBrowser } from '../files/files.svelte.ts';
    import { all, clampZoom, fitted, ratio, zoomed, type Size } from '../image/image-view.ts';
    import { addToSequence, dragClip, markKey } from './clip-marks.ts';
    import { carriesFiles, dropMedia } from './video-drop.ts';
    import { isFullScreen } from '#lib/app/full-screen.svelte.ts';
    import { ControlsFade } from './controls-fade.svelte.ts';
    import { Player } from './player.svelte.ts';
    import { marked, rateOf } from './video-time.ts';
    import ScopesPanel from './ScopesPanel.svelte';
    import Transport from './Transport.svelte';
    import VideoCanvas from './VideoCanvas.svelte';
    import VideoSidebar from './VideoSidebar.svelte';
    import { browseMenu, channelChoices, channelItems, clipMenu, frameMenu, playbackMenu, viewMenu, type Viewer } from './video-menus.ts';
    import { followPlayback, playbackUrl, type Playback } from './playback.ts';
    import { describeFile, MEDIA_EXTENSIONS, remember, shownIn, showMedia, videoSpace, type MediaInfo, type Opened } from './video-space.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = videoSpace(area);
    const shown = $derived(shownIn(space));
    const key = $derived(JSON.stringify(shown.value ?? null));

    const player = new Player();
    player.onrest = (time) => { if (!space.follow) space.time = time; };

    // In full screen the transport fades until the pointer moves (`controls-fade.svelte.ts`).
    const fade = new ControlsFade();
    $effect(() => fade.follow(isFullScreen(area.id)));

    let playback = $state<Playback | null>(null);
    let error = $state('');
    let info = $state<MediaInfo | null>(null);
    let size = $state<Size | null>(null);
    /** Each frame drawn, for the scopes. */
    let drawn = $state(0);
    /** How often the file shown has changed on disk, so it's asked about again. */
    let changes = $state(0);

    // How the engine plays it: asked again as it changes, as its proxy's size does, and as its
    // file does on disk.
    $effect(() => {
        const given = key;
        const pct = space.proxy;
        void changes;
        playback = null;
        error = '';
        untrack(() => {
            player.time = 0;
            player.duration = 0;
        });
        if (given === 'null') return;
        return followPlayback(JSON.parse(given), pct, (p, e) => { playback = p; error = e; });
    });

    // What a file holds, for the sidebar.
    $effect(() => {
        const path = shown.path;
        void changes;
        info = null;
        if (!path) return;
        untrack(() => remember({ path, media: null, from: space.from }));
        let gone = false;
        void describeFile(path).then((got) => { if (!gone) info = got; });
        return () => { gone = true; };
    });

    $effect(() => watchShown(shown.path ? [shown.path] : []));

    $effect(() => onDataChange((c) => {
        if (shown.path && (c.what === '*' || (c.what === 'files' && c.paths?.includes(shown.path)))) changes++;
    }));

    // The frame rate and length to count in, from the engine's answer until the video says.
    $effect(() => {
        if (!playback) return;
        const { frame_rate, duration } = playback;
        untrack(() => {
            player.rate = rateOf(frame_rate);
            if (!player.duration) player.duration = duration;
        });
    });

    const src = $derived(playback?.ready ? playbackUrl(playback) : '');

    // In and Out, and Loop, for where it plays.
    $effect(() => { player.loop = space.loop; });
    $effect(() => { player.range = space.mark_in === null && space.mark_out === null ? null : marked(space.mark_in, space.mark_out, player.frames); });

    // ── Acting on it ─────────────────────────────────────────────────────────

    function ask_open() {
        chooseFile({
            title: t('Open Media'),
            action: t('Open'),
            action_icon: 'lucide:folder-open',
            mode: 'open',
            extensions: MEDIA_EXTENSIONS,
            start: (space.path && parent(space.path)) || undefined,
            onpick: (path) => showMedia(area, { path, media: null, from: { name: baseName(path) } })
        });
    }

    function close() {
        player.pause();
        space.path = null;
        space.media = null;
        space.from = null;
        space.follow = false;
        space.zoom = null;
        space.time = 0;
        space.mark_in = space.mark_out = null;
    }

    let body = $state<HTMLDivElement>();
    const view_size = (): Size => ({ width: body?.clientWidth ?? 0, height: body?.clientHeight ?? 0 });

    function set(v: { zoom: number; x: number; y: number }) {
        space.zoom = v.zoom;
        space.x = v.x;
        space.y = v.y;
    }

    const current = () => (size ? (space.zoom === null ? all(size, view_size()) : { zoom: space.zoom, x: space.x, y: space.y }) : null);

    // svelte-ignore state_referenced_locally
    const viewer: Viewer = {
        area: area.id,
        space,
        player,
        get shown() { return shown; },
        open: ask_open,
        close,
        home: (exact) => {
            if (!size) return;
            if (exact) set(fitted(size, view_size()));
            else space.zoom = null;
        },
        zoomTo: (zoom) => { const v = current(); if (v) set(zoomed(v, zoom, view_size())); },
        zoomBy: (step) => { const v = current(); if (v) set(zoomed(v, clampZoom(v.zoom * step), view_size())); },
        showOpened: (o: Opened) => showMedia(area, o),
        follow: () => {
            space.follow = true;
            space.zoom = null;
            space.mark_in = space.mark_out = null;
        }
    };

    const zoom_label = $derived.by(() => {
        void space.zoom;
        void size;
        const v = current();
        return v ? ratio(v.zoom) : '';
    });

    function context(e: MouseEvent) {
        if (!shown.value) return;
        e.preventDefault();
        e.stopPropagation();
        openContextMenu(e.clientX, e.clientY, frameMenu(viewer), t('Clip'));
    }

    // ── Keys ─────────────────────────────────────────────────────────────────

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id) return;
        fade.wake();
        if (e.defaultPrevented || typing(e)) return;
        const ctrl = e.ctrlKey || e.metaKey;
        const key = e.key.toLowerCase();
        const digit = /^(?:Numpad|Digit)([1248])$/.exec(e.code)?.[1];
        if (e.altKey && !ctrl && !e.shiftKey && key === 'o') ask_open();
        else if (markKey(viewer, e)) { /* I, O and Alt+X: In and Out */ }
        else if (ctrl || e.altKey) return;
        else if (e.key === ' ' && !e.shiftKey) player.toggle();
        else if (e.key === 'ArrowLeft') e.shiftKey ? player.toStart() : player.step(-1);
        else if (e.key === 'ArrowRight') e.shiftKey ? player.toEnd() : player.step(1);
        else if (e.key === 'Home') viewer.home(e.shiftKey);
        else if (digit && !e.shiftKey) viewer.zoomTo(1 / Number(digit));
        else if (e.code === 'NumpadAdd' || e.key === '+' || e.key === '=') viewer.zoomBy(1.25);
        else if (e.code === 'NumpadSubtract' || e.key === '-') viewer.zoomBy(1 / 1.25);
        else if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
        else return;
        e.preventDefault();
    }

    // ── Dropping media from a File Browser ───────────────────────────────────

    let dropping = $state(false);

    function dragover(e: DragEvent) {
        if (!carriesFiles(e)) return;
        e.preventDefault();
        e.dataTransfer!.dropEffect = 'copy';
        dropping = true;
    }

    function drop(e: DragEvent) {
        dropping = false;
        if (carriesFiles(e)) { e.preventDefault(); dropMedia(area, e); }
    }

    const channel = $derived(channelChoices().find((c) => c.value === space.channels) ?? channelChoices()[0]);
    const progress = $derived(Math.round((playback?.progress ?? 0) * 100));

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [
    { id: 'clip', label: t('Clip'), items: () => clipMenu(viewer) },
    { id: 'view', label: t('View'), items: () => viewMenu(viewer) },
    { id: 'playback', label: t('Playback'), items: () => playbackMenu(viewer) }
]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:clapperboard"
            noun={t('clip')}
            heading={t('Clips')}
            browser={() => browseMenu(viewer)}
            name={space.follow ? t('Preview') : shown.from?.name || undefined}
            tooltip={shown.path ?? undefined}
            onopen={ask_open}
            open_title={tip('Open a video or sound file')}
            onclose={shown.value ? close : undefined}
        />
    {/snippet}
    {#snippet right()}
        {#if zoom_label && playback?.video}
            <div class="vp-zoom" data-tooltip={tip('Zoom: Home frames it, Numpad 1 is 1:1')}>{zoom_label}</div>
        {/if}
        <ViewTransformPanel settings={space} onchange={(c) => Object.assign(space, c)} />
        <MenuButton size="xs" compact icon={channel.icon} label={channel.label} aria_label={t('Display Channels: {channel}', { channel: channel.label })} tooltip={tip('Display Channels')} heading={t('Display Channels')} items={() => channelItems(viewer)} />
        <Button
            size="xs" compact
            variant={space.follow ? 'solid' : 'ghost'}
            icon="lucide:eye"
            aria_label={t('Follow Previews')}
            tooltip={tip('Follow Previews: play the Media a Preview showed last')}
            onclick={() => (space.follow ? (space.follow = false) : viewer.follow())}
        />
        <HeaderToggles
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="vp" class:is-dropping={dropping} class:is-faded={fade.faded} role="presentation" onpointermove={(e) => fade.moved(e)} ondragover={dragover} ondragleave={() => (dropping = false)} ondrop={drop}>
    <div class="vp-main">
        <div class="vp-body" bind:this={body}>
            {#if error}
                <div class="vp-empty">
                    <EmptyState icon="lucide:video-off" title={t('It can’t be played')} description={error} />
                </div>
            {:else if src && playback}
                {#key src}
                    <VideoCanvas
                        {area} {src} {player}
                        video={playback.video}
                        start={space.follow ? 0 : space.time}
                        onsize={(s) => (size = s)}
                        onfailed={(why) => (error = why)}
                        oncontextmenu={context}
                        onframe={() => drawn++}
                    />
                {/key}
            {:else if playback}
                <div class="vp-empty">
                    <div class="vp-making">
                        <ProgressBar value={progress} show_value label={t('Making a proxy to play…')} />
                    </div>
                </div>
            {:else if shown.value}
                <div class="vp-empty">
                    <div class="vp-making"><ProgressBar indeterminate aria_label={t('Reading the media…')} /></div>
                </div>
            {:else}
                <div class="vp-empty">
                    <EmptyState
                        icon="lucide:clapperboard"
                        title={space.follow ? t('No Preview has shown Media yet') : t('No media open')}
                        description={space.follow ? tip('Run a workflow with a Preview of Media, and it plays here.') : tip('Open a video or sound file, follow Previews, or drop one here from a File Browser.')}
                    >
                        {#snippet actions()}
                            <Button size="sm" icon="lucide:folder-open" onclick={ask_open}>{t('Open…')}</Button>
                        {/snippet}
                    </EmptyState>
                </div>
            {/if}
        </div>
        <div class="vp-controls" role="presentation" onpointerenter={() => fade.hold(true)} onpointerleave={() => fade.hold(false)}>
            <Transport {area} {player} disabled={!src || !!error} clip={!!shown.path && !error} ondrag={(e) => dragClip(viewer, e)} onadd={() => addToSequence(viewer)} />
        </div>
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'footage', label: t('Footage'), icon: 'lucide:clapperboard' }, { value: 'scopes', label: t('Scopes'), icon: 'lucide:chart-column' }]} tab={space.tab} ontab={(v) => (space.tab = v)} onclose={() => (space.sidebar = false)} width="16rem">
            {#if space.tab === 'scopes'}
                <ScopesPanel source={() => player.video} {drawn} settings={{ view: space.view, exposure: space.exposure, gamma: space.gamma }} />
            {:else}
                <VideoSidebar
                    path={shown.path}
                    from={shown.from}
                    follow={space.follow}
                    {playback}
                    {info}
                    proxy={space.proxy}
                    onproxy={(n) => (space.proxy = n)}
                    onshow={canShowInFileBrowser() ? () => shown.path && void showInFileBrowser(shown.path, false) : undefined}
                />
            {/if}
        </EditorSidebar>
    {/if}
</div>


<style>

    .vp {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .vp.is-dropping {
        outline:        var(--border-width-md) dashed var(--colour-accent);
        outline-offset: calc(-1 * var(--border-width-md));
    }

    .vp-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .vp-controls { transition: opacity var(--duration-normal) var(--ease-out); }
    .vp.is-faded .vp-controls { opacity: 0; }
    .vp.is-faded { cursor: none; } /* full screen, the pointer still */

    .vp-body {
        position:   relative;
        overflow:   hidden;
        flex:       1;
        min-height: 0;
    }

    .vp-empty {
        position:        absolute;
        inset:           0;
        display:         flex;
        align-items:     safe center;
        justify-content: safe center;
        padding:         var(--space-xl);
        overflow:        auto;
    }

    .vp-making { width: min(20rem, 100%); }

    .vp-zoom {
        min-width:   3rem;
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
        text-align:  end;
        font-variant-numeric: tabular-nums;
    }

</style>
