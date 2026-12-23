<!-- The Image Viewer's sidebar, its Image tab (docs/editors/image-viewer.md#the-sidebar): what the
     image is, as Image Info says, and where it came from: a file, a resource, a run's result or a
     Preview, with what acts on it. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { bytes } from '#lib/utils/bytes.ts';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { ImageFrom, ImageInfo } from './image-space.svelte.ts';

    interface Props {
        ref:     string | null;
        path:    string | null;
        from:    ImageFrom | null;
        follow:  boolean;
        info:    ImageInfo | null;
        size:    { width: number; height: number } | null;
        /** What acts on it: the Image menu's items, as buttons. */
        onshow?: () => void;
        onkeep?: () => void;
        onsave?: () => void;
    }

    let { ref, path, from, follow, info, size, onshow, onkeep, onsave }: Props = $props();

    const num = (n: number) => n.toLocaleString(locale());

    /** A depth as Image Info gives it, in words. */
    function depth(d: string): string {
        if (d === 'half') return t('Half float');
        if (d === 'float') return t('Float');
        return t(['{n} bit', '{n} bits'], { n: Number(d) });
    }

    const source = $derived(
        follow ? t('Preview')
        : path ? t('File')
        : from?.resource ? t('Resource')
        : from?.workflow ? t('Run result')
        : t('Reference')
    );

</script>

{#if !ref && !path}
    <div class="esb-empty">{t('No image shown.')}</div>
{:else}
    <dl class="is-props">
        {#if from?.name && !follow}<div><dt>{t('Name')}</dt><dd translate="no">{from.name}</dd></div>{/if}
        <div><dt>{t('Source')}</dt><dd>{source}</dd></div>
        {#if path}<div><dt>{t('Path')}</dt><dd class="is-path" translate="no">{path}</dd></div>{/if}
        {#if from?.workflow}<div><dt>{t('Workflow')}</dt><dd translate="no">{from.workflow}</dd></div>{/if}
        {#if from?.output}<div><dt>{t('Output')}</dt><dd translate="no">{from.output}</dd></div>{/if}
        {#if follow && from?.node}<div><dt>{t('Node')}</dt><dd class="is-path" translate="no">{from.node}</dd></div>{/if}
        {#if ref}<div><dt>{t('Reference')}</dt><dd class="is-path" translate="no">{ref}</dd></div>{/if}
        {#if info ?? size}
            {@const w = info?.width ?? size?.width ?? 0}
            {@const h = info?.height ?? size?.height ?? 0}
            <div><dt>{t('Size')}</dt><dd>{t('{width} × {height} px', { width: num(w), height: num(h) })}</dd></div>
        {/if}
        {#if info}
            <div><dt>{t('Format')}</dt><dd>{info.format.toUpperCase()}</dd></div>
            <div><dt>{t('File size')}</dt><dd>{bytes(info.size)}</dd></div>
            <div><dt>{t('Transparency')}</dt><dd>{info.has_transparency ? t('Yes') : t('None')}</dd></div>
            <div><dt>{t('Channels')}</dt><dd translate="no">{info.channels}</dd></div>
            <div><dt>{t('Depth')}</dt><dd>{depth(info.depth)}</dd></div>
            {#if path && info.layers.length > 1}
                <div><dt>{t('Layer')}</dt>{#if info.layer}<dd translate="no">{info.layer}</dd>{:else}<dd>{t('Unnamed', null, 'layer')}</dd>{/if}</div>
                <div><dt>{t('Layers')}</dt><dd>{info.layers.length}</dd></div>
            {/if}
        {/if}
    </dl>

    <div class="is-actions">
        {#if path && onshow}
            <Button size="xs" compact variant="outline" icon="lucide:folder-search" onclick={onshow}>{t('Show in File Browser')}</Button>
        {/if}
        {#if ref && onsave}
            <Button size="xs" compact variant="outline" icon="lucide:save" onclick={onsave}>{t('Save As…')}</Button>
        {/if}
        {#if ref && onkeep}
            <Button size="xs" compact variant="outline" icon="lucide:image-plus" tooltip={tip('In the Resource Manager’s Images, cleaned up and made WebP')} onclick={onkeep}>{t('Keep as Resource')}</Button>
        {/if}
    </div>
{/if}


<style>

    .is-props {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        margin:         0;
        padding:        0;
        border:         none;
    }

    .is-props > div {
        display:               grid;
        grid-template-columns: 5.5rem 1fr;
        gap:                   var(--space-xs);
    }

    .is-props dt,
    .is-props dd {
        margin:    0;
        padding:   0;
        border:    none;
        font-size: var(--font-size-xs);
    }

    .is-props dt { color: var(--colour-text-tertiary); font-weight: normal; }
    .is-path     { word-break: break-all; }

    .is-actions {
        display:        flex;
        flex-direction: column;
        align-items:    flex-start;
        gap:            var(--space-3xs);
        margin-top:     var(--space-sm);
    }

</style>
