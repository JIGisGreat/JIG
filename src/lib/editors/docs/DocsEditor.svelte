<!-- The Docs editor (docs/editors/docs.md#the-docs-editor), laid out as the Blender Manual's site:
     the contents in the toolbar (T, `DocContents.svelte`), the page in the body (`DocBody.svelte`),
     its headings in the sidebar (N, `DocHeadings.svelte`). Links between pages are followed in
     place, with Back and Forward; the page and the heading being read are the area's. While the
     header's search has words, the body lists the sections found (`DocResults.svelte`). -->
<script lang="ts">

    import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import DocBody from './DocBody.svelte';
    import DocContents from './DocContents.svelte';
    import DocHeadings from './DocHeadings.svelte';
    import DocResults from './DocResults.svelte';
    import { back, docs, docsSpace, forward, go, loadMap, MAP, overviewsOf, pageAt, refreshDocs, type DocPage, type DocText } from './docs.svelte.ts';
    import { groupName } from './doc-words.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const s = docsSpace(area);

    void loadMap();

    const ICON = 'lucide:book-open';

    let shown = $state<DocText | null>(null);

    const title = $derived(pageAt(s.page)?.title ?? (shown?.page === s.page ? shown.title : s.page));

    /** Every page, in the map's groups: a second way to the contents. */
    // The pages, under their groups as the map has them: a few hundred, so a mega menu.
    const browse_menu = (): BrowserMenu => {
        const pages = new Map<string, DocPage>(docs.groups.flatMap((g) => g.pages.map((p) => [p.path, p])));
        return {
        create: [],
        recent: [],
        all: docs.groups.flatMap((g) => g.pages.map((p): BrowserEntry => ({
            id: p.path,
            // A split page's pages named after their overview: "The window › Areas".
            label: [...overviewsOf(p, pages), p].map((each) => each.title).join(' › '),
            icon: 'lucide:file-text',
            description: p.covers || undefined,
            keywords: p.path,
            group: groupName(g.name),
            checked: p.path === s.page,
            onclick: () => go(s, { page: p.path, at: '' })
        })))
        };
    };

    const view_items = (): MenuButtonItem[] => [
        { id: 'back', label: t('Back'), icon: 'lucide:arrow-left', keys: t('Alt+Left', null, 'key'), disabled: !s.back.length, onclick: () => back(s) },
        { id: 'forward', label: t('Forward'), icon: 'lucide:arrow-right', keys: t('Alt+Right', null, 'key'), disabled: !s.forward.length, onclick: () => forward(s) },
        { id: 'map', label: t('The Map'), icon: 'lucide:map', description: tip('Every page, with what it covers and its status'), onclick: () => go(s, { page: MAP, at: '' }) },
        { id: 'contents', label: t('Contents'), keys: t('T', null, 'key'), separator: true, checked: s.contents, onclick: () => (s.contents = !s.contents) },
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: s.sidebar, onclick: () => (s.sidebar = !s.sidebar) },
        { id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', description: tip('Read the docs again, as they’re written'), separator: true, onclick: () => void refreshDocs() },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || typing(e) || e.ctrlKey || e.metaKey) return;
        const key = e.key.toLowerCase();
        if (e.altKey && e.key === 'ArrowLeft') back(s);
        else if (e.altKey && e.key === 'ArrowRight') forward(s);
        else if (e.altKey || e.shiftKey) return;
        else if (key === 't') s.contents = !s.contents;
        else if (key === 'n') s.sidebar = !s.sidebar;
        else return;
        e.preventDefault();
    }

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [{ id: 'view', label: t('View'), items: view_items }]}>
    {#snippet left()}
        <div class="de-nav">
            <Button size="xs" compact variant="ghost" icon="lucide:arrow-left" aria_label={t('Back')} tooltip={tip('Back ({key})', { key: t('Alt+Left', null, 'key') })} disabled={!s.back.length} onclick={() => back(s)} />
            <Button size="xs" compact variant="ghost" icon="lucide:arrow-right" aria_label={t('Forward')} tooltip={tip('Forward ({key})', { key: t('Alt+Right', null, 'key') })} disabled={!s.forward.length} onclick={() => forward(s)} />
        </div>
    {/snippet}
    {#snippet centre()}
        <div class="de-centre">
            <DataBlockSelector icon={ICON} noun={t('page')} heading={t('Docs')} browser={browse_menu} onbrowse={() => void loadMap()} name={title} tooltip={s.page} />
            <!-- The engine searches, once typing settles. -->
            <SearchInput compact aria_label={t('Search the docs')} placeholder={t('Search the docs')} settle={200} bind:value={s.query} />
        </div>
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            toolbar={{ shown: s.contents, onclick: () => (s.contents = !s.contents), label: t('Contents'), tooltip: tip('Contents ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: s.sidebar, onclick: () => (s.sidebar = !s.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="de">
    {#if s.contents}
        <EditorToolbar {area} width="16rem" label={t('Contents')}>
            {#if docs.failed}
                <div class="esb-empty">{t('Couldn’t read the docs: {error}', { error: docs.failed })}</div>
            {:else}
                <DocContents {area} />
            {/if}
        </EditorToolbar>
    {/if}

    {#if s.query.trim()}
        <DocResults {area} />
    {:else}
        <DocBody {area} bind:shown />
    {/if}

    {#if s.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'page', label: t('On This Page'), icon: 'lucide:list' }]} onclose={() => (s.sidebar = false)} width="16rem">
            <DocHeadings {area} {shown} />
        </EditorSidebar>
    {/if}
</div>

<style>

    .de {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .de-nav { display: flex; }

    .de-centre {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

</style>
