<!-- The design system's media as a widget's (./media.ts): a Video, an Audio player and a Map. One
     from the web loads only when asked, as an Image's picture does, so a widget, an imported one
     too, can't send what it shows to a server by its address, unless Preferences › Interface ›
     Pictures from the Web allows its site; a Map is always OpenStreetMap's, in a sandboxed frame.
     A Video or an Audio player with nothing to play yet draws a placeholder its size. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import AudioPlayer from '#lib/components/AudioPlayer.svelte';
    import Button from '#lib/components/Button.svelte';
    import MapEmbed from '#lib/components/MapEmbed.svelte';
    import VideoPlayer from '#lib/components/VideoPlayer.svelte';
    import { pictureAllowed, pictureHost, pictureShown, PRINTED, printing } from '#lib/components/web-pictures.svelte.ts';
    import DisplayPlaceholder from './DisplayPlaceholder.svelte';
    import { MAP_HOST, mapEmbed } from './map.ts';
    import type { LayoutComponent, WidgetInstance } from './layouts.svelte.ts';
    import { pictureUrl } from './values.ts';

    interface Props {
        inst: WidgetInstance;
        c:    LayoutComponent;
        edit: boolean;
    }

    let { inst, c, edit }: Props = $props();

    const p = (id: string) => inst.prop(c, id);
    const str = (id: string) => String(p(id) ?? '').trim();
    const num = (id: string, at: number) => (Number.isFinite(Number(p(id))) ? Number(p(id)) : at);

    const remote = (src: string) => /^https?:\/\//i.test(src);

    /** What was clicked to load here. */
    let shown = $state('');

    /** Whether it waits to be asked for: from the web, not yet shown or allowed. */
    const asks = (src: string) => remote(src) && shown !== src && !pictureAllowed(src);

    function show(src: string) {
        shown = src;
        pictureShown(src);
    }

    const RATIOS = ['16:9', '4:3', '1:1', '21:9'];
    const ratio = $derived((RATIOS.includes(str('ratio')) ? str('ratio') : '16:9') as '16:9');

    /** A Video's poster: one from the web shows only once allowed, or with its video's site. */
    function poster(src: string): string | undefined {
        const at = str('poster');
        if (!at || (remote(at) && asks(at) && pictureHost(at) !== pictureHost(src))) return undefined;
        return pictureUrl(at);
    }

    /** Whether the map waits to be asked for. Rendered, it's always left out, named in Render
        Layout's answer as a Map with its tile server, since its address is no one picture's. */
    function mapAsks(): boolean {
        if (!printing.on) return asks(MAP_HOST);
        printing.skipped.add(`Map (${pictureHost(MAP_HOST)})`);
        return true;
    }

    const map = $derived(c.type === 'map' ? mapEmbed(num('latitude', 0), num('longitude', 0), num('zoom', 13), !!p('marker')) : '');

</script>

{#snippet ask(src: string, label: string, icon: string)}
    {#if printing.on}
        <!-- Rendered (Render Layout): an empty frame, its address in Render Layout's answer. -->
        <DisplayPlaceholder {icon} style={PRINTED} />
    {:else}
        <div><Button size="xs" compact variant="ghost" {icon} onclick={() => show(src)}>{label}</Button></div>
    {/if}
{/snippet}


{#if c.type === 'video'}
    {@const src = str('src')}
    {#if !src}
        <DisplayPlaceholder icon="lucide:clapperboard" label={edit ? t('No video') : undefined} style="width: 100%; aspect-ratio: {ratio.replace(':', ' / ')};" />
    {:else if asks(src)}
        {@render ask(src, t('Show video from {host}', { host: pictureHost(src) }), 'lucide:clapperboard')}
    {:else}
        <div class="mw-own" translate="no">
            <VideoPlayer src={pictureUrl(src)} poster={poster(src)} title={str('title') || undefined} {ratio} loop={!!p('loop')} />
        </div>
    {/if}
{:else if c.type === 'audio'}
    {@const src = str('src')}
    {#if !src}
        <DisplayPlaceholder icon="lucide:audio-lines">
            <AudioPlayer src="" title={str('title') || undefined} artist={str('artist') || undefined} />
        </DisplayPlaceholder>
    {:else if asks(src)}
        {@render ask(src, t('Load audio from {host}', { host: pictureHost(src) }), 'lucide:audio-lines')}
    {:else}
        <div class="mw-own" translate="no">
            <AudioPlayer src={pictureUrl(src)} title={str('title') || undefined} artist={str('artist') || undefined} loop={!!p('loop')} />
        </div>
    {/if}
{:else if c.type === 'map'}
    {#if mapAsks()}
        {@render ask(MAP_HOST, t('Show map from {host}', { host: pictureHost(MAP_HOST) }), 'lucide:map')}
    {:else}
        <MapEmbed src={map} {ratio} rounded={!!p('rounded')} sandbox="allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox" />
    {/if}
{/if}

<style>

    .mw-own { display: contents; }

</style>
