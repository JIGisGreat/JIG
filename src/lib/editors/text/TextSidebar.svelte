<!-- The Text Editor's sidebar (N): the open text's file, its size, encoding and counts, a Fountain
     script's pages as the engine prints them and about how long it runs, a minute a page, and
     Show in File Browser for a File Browser in this workspace. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import { activeWorkspace, workspaceAreas } from '#lib/app/layout.svelte.ts';
    import { encodingLabel, fmtDate, parent } from '../files/files.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import { isFountain } from './modes.ts';
    import { paged } from './screenplay.ts';
    import type { Text } from './texts.svelte.ts';

    interface Props {
        text: Text;
    }

    let { text }: Props = $props();

    const stats = $derived.by(() => {
        const c = text.content;
        return {
            lines: c ? c.split('\n').length : 0,
            words: c.trim() ? c.trim().split(/\s+/).length : 0,
            characters: c.length
        };
    });

    /** A script's pages, counted again once typing pauses, as Reading follows it. */
    let pages: number | null = $state(null);
    $effect(() => {
        if (!isFountain(text.name)) {
            pages = null;
            return;
        }
        const source = text.content;
        let gone = false;
        const count = () => void paged(source).then((p) => !gone && (pages = p.count), () => undefined);
        const timer = setTimeout(count, untrack(() => pages) === null ? 0 : 500);
        return () => {
            gone = true;
            clearTimeout(timer);
        };
    });

    /** Shown in a File Browser of this workspace, if there is one. */
    const browser = $derived(activeWorkspace() ? workspaceAreas(activeWorkspace()!).find((a) => a.type === 'files') : undefined);

    function reveal() {
        const folder = text.path ? parent(text.path) : null;
        const s = browser?.spaces.files as { path?: string } | undefined;
        if (folder && s) s.path = folder;
    }

</script>

<dl class="te-props">
    <div><dt>{t('Name')}</dt><dd>{text.name}</dd></div>
    <div><dt>{t('Path')}</dt><dd class="te-path">{text.path ?? t('Not saved yet')}</dd></div>
    {#if text.info}
        <div><dt>{t('Size')}</dt><dd>{bytes(text.info.size)}</dd></div>
        <div><dt>{t('Modified')}</dt><dd>{fmtDate(text.info.modified)}</dd></div>
    {/if}
    <div><dt>{t('Encoding')}</dt><dd>{encodingLabel(text.encoding)}</dd></div>
    <div><dt>{t('Lines')}</dt><dd>{stats.lines.toLocaleString(locale())}</dd></div>
    <div><dt>{t('Words')}</dt><dd>{stats.words.toLocaleString(locale())}</dd></div>
    <div><dt>{t('Characters')}</dt><dd>{stats.characters.toLocaleString(locale())}</dd></div>
    {#if pages !== null}
        <div><dt>{t('Pages')}</dt><dd>{pages.toLocaleString(locale())}</dd></div>
        {#if pages > 0}
            <div><dt>{t('Running time')}</dt><dd>{t(['About {n} minute', 'About {n} minutes'], { n: pages })}</dd></div>
        {/if}
    {/if}
</dl>
{#if text.path && browser}
    <Button size="xs" compact variant="outline" icon="lucide:folder-search" onclick={reveal}>{t('Show in File Browser')}</Button>
{/if}

<style>

    .te-props {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        margin:         0;
        padding:        0;
        border:         none;
    }

    .te-props > div {
        display:               grid;
        grid-template-columns: 5.5rem 1fr;
        gap:                   var(--space-xs);
    }

    .te-props dt,
    .te-props dd {
        margin:    0;
        padding:   0;
        border:    none;
        font-size: var(--font-size-xs);
    }

    .te-props dt { color: var(--colour-text-tertiary); font-weight: normal; }
    .te-path     { word-break: break-all; }

</style>
