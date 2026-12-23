<!-- The Media Player's sidebar, its Footage tab (docs/editors/video-player.md#the-sidebar), as
     Blender's Movie Clip Editor's Footage Settings and Proxy panels: where the media came from,
     what it is (a file's as Media Info says), how it's played (the file as it is or a proxy, and
     the proxy's size), with Show in File Browser. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Select from '#lib/components/Select.svelte';
    import { duration as inWords } from '#lib/app/when.ts';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import type { Playback } from './playback.ts';
    import type { MediaFrom, MediaInfo } from './video-space.svelte.ts';
    import { frameCount } from './video-time.ts';

    interface Props {
        path:     string | null;
        from:     MediaFrom | null;
        follow:   boolean;
        playback: Playback | null;
        info:     MediaInfo | null;
        /** The proxy's size asked for: 0 for Automatic. */
        proxy:    number;
        onproxy:  (size: number) => void;
        onshow?:  () => void;
    }

    let { path, from, follow, playback, info, proxy, onproxy, onshow }: Props = $props();

    const num = (n: number, digits = 0) => n.toLocaleString(locale(), { maximumFractionDigits: digits });

    const source = $derived(follow ? t('Preview') : path ? t('File') : from?.workflow ? t('Run result') : t('Media'));

    const sizes = $derived([
        { value: '0', label: t('Automatic') },
        ...[25, 50, 75, 100].map((n) => ({ value: String(n), label: t('{n}%', { n }) }))
    ]);

</script>

{#if !playback && !path && !from}
    <div class="esb-empty">{t('No media shown.')}</div>
{:else}
    <CollapsibleSection compact title={t('Footage Settings')} open>
        <dl class="vs-props">
            {#if from?.name && !follow}<div><dt>{t('Name')}</dt><dd translate="no">{from.name}</dd></div>{/if}
            <div><dt>{t('Source')}</dt><dd>{source}</dd></div>
            {#if path}<div><dt>{t('Path')}</dt><dd class="vs-path" translate="no">{path}</dd></div>{/if}
            {#if from?.workflow}<div><dt>{t('Workflow')}</dt><dd translate="no">{from.workflow}</dd></div>{/if}
            {#if from?.output}<div><dt>{t('Output')}</dt><dd translate="no">{from.output}</dd></div>{/if}
            {#if follow && from?.node}<div><dt>{t('Node')}</dt><dd class="vs-path" translate="no">{from.node}</dd></div>{/if}
            {#if playback}
                {#if playback.video}
                    <div><dt>{t('Size')}</dt><dd>{t('{width} × {height} px', { width: num(playback.width), height: num(playback.height) })}</dd></div>
                    <div><dt>{t('Frame Rate')}</dt><dd>{t('{n} fps', { n: num(playback.frame_rate, 3) })}</dd></div>
                {/if}
                <div><dt>{t('Duration')}</dt><dd>{inWords(playback.duration * 1000)}</dd></div>
                {#if playback.video}
                    <div><dt>{t('Frames', null, 'video')}</dt><dd>{num(info?.frames || frameCount(playback.duration, playback.frame_rate))}</dd></div>
                {/if}
            {/if}
            {#if info}
                {#if info.video_codec}<div><dt>{t('Video Codec')}</dt><dd translate="no">{info.video_codec}</dd></div>{/if}
                {#if info.audio_codec}<div><dt>{t('Audio Codec')}</dt><dd translate="no">{info.audio_codec}</dd></div>{/if}
                {#if info.sample_rate}<div><dt>{t('Sample Rate')}</dt><dd>{t('{n} Hz', { n: num(info.sample_rate) })}</dd></div>{/if}
                {#if info.channels}<div><dt>{t('Channels')}</dt><dd>{num(info.channels)}</dd></div>{/if}
                {#if info.bit_rate}<div><dt>{t('Bit Rate')}</dt><dd>{t('{n} kb/s', { n: num(info.bit_rate / 1000) })}</dd></div>{/if}
            {/if}
            {#if playback && !playback.video && playback.audio}
                <div><dt>{t('Picture')}</dt><dd>{t('None: sound only')}</dd></div>
            {/if}
        </dl>
        {#if path && onshow}
            <div class="vs-actions">
                <Button size="xs" compact variant="outline" icon="lucide:folder-search" onclick={onshow}>{t('Show in File Browser')}</Button>
            </div>
        {/if}
    </CollapsibleSection>

    <CollapsibleSection compact title={t('Proxy')} open>
        <dl class="vs-props">
            <div>
                <dt>{t('Playing')}</dt>
                <dd>
                    {#if !playback}—
                    {:else if playback.file}{t('The file as it is')}
                    {:else if playback.ready}{t('A proxy at {n}%', { n: playback.size ?? 100 })}
                    {:else}{t('Making a proxy at {n}%…', { n: playback.size ?? 100 })}
                    {/if}
                </dd>
            </div>
        </dl>
        <div class="vs-field">
            <Select compact label={t('Proxy Size')} options={sizes} value={String(proxy)} disabled={!!playback?.file} tooltip={t('The size a proxy is made at, of the media’s: Automatic is the smallest at least 640 pixels wide. A file the browser plays as it is needs none.')} onchange={(o) => o && onproxy(Number(o.value))} />
        </div>
    </CollapsibleSection>
{/if}


<style>

    .vs-props {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        margin:         0;
        padding:        0;
        border:         none;
    }

    .vs-props > div {
        display:               grid;
        grid-template-columns: 5.5rem 1fr;
        gap:                   var(--space-xs);
    }

    .vs-props dt,
    .vs-props dd {
        margin:    0;
        padding:   0;
        border:    none;
        font-size: var(--font-size-xs);
    }

    .vs-props dt { color: var(--colour-text-tertiary); font-weight: normal; }
    .vs-path     { word-break: break-all; }

    .vs-actions {
        display:     flex;
        align-items: flex-start;
        margin-top:  var(--space-sm);
    }

    .vs-field { margin-top: var(--space-xs); }

</style>
