<!-- The Sites editor (docs/editors/sites/README.md): a site's pages and posts, WordPress-light. The
     site shown in the header's browser, with a search; its views in the toolbar (T): its Pages
     (draft Pages, published ones and their redirects) and its Posts (with theirs) each a list, or a
     post being written in its place, its Tags, its web templates, and its Settings, a page-wide
     form in tabs; the row's fields in the sidebar (N). A site in more than one language has its
     lists narrowed to one by the header's filter. Its state is a SitesView
     (`sites-view.svelte.ts`), and its menus and keys are in `sites-menus.ts`. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { nativeName, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import Select from '#lib/components/Select.svelte';
    import ProjectFilter from '#lib/app/ProjectFilter.svelte';
    import { place } from '#lib/app/project.svelte.ts';
    import { loadLayouts } from '../layout/layouts.svelte.ts';
    import { loadThemes } from '../theme/themes.svelte.ts';
    import PostWriter from './PostWriter.svelte';
    import RowFields from './RowFields.svelte';
    import SiteDialogs from './SiteDialogs.svelte';
    import SiteRows from './SiteRows.svelte';
    import SiteSettings from './SiteSettings.svelte';
    import SiteViews from './SiteViews.svelte';
    import TagFields from './TagFields.svelte';
    import TagRows from './TagRows.svelte';
    import TemplateFields from './TemplateFields.svelte';
    import TemplateRows from './TemplateRows.svelte';
    import { loadSites, sites, updateSite } from './sites.svelte.ts';
    import { browseMenu, headerMenus, keydown, newPostLabel } from './sites-menus.ts';
    import { SitesView } from './sites-view.svelte.ts';
    import { EVERY_LANGUAGE } from './site-rows.ts';
    import { simpleSiteAbout } from './site-words.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const sv = new SitesView(area);
    const { space } = sv;

    void loadSites();
    void loadLayouts();
    void loadThemes();

    // The site's posts, asked for as it's shown.
    const site_id = $derived(sv.site?.id);
    $effect(() => {
        void site_id;
        untrack(() => sv.load());
    });
    // The post written, or the one selected, read for its fields.
    const post_id = $derived(space.writing ?? (sv.row?.kind === 'post' ? sv.row.key : null));
    $effect(() => {
        const id = post_id;
        untrack(() => sv.follow(id));
    });
    $effect(() => () => sv.follow(null));

    let search_box: HTMLDivElement | undefined = $state();
    /** The language filter's choices: every language, then each of the site's by its own name. */
    const languageOptions = (tags: string[]) => [{ value: EVERY_LANGUAGE, label: t('Every Language') }, ...tags.map((tag) => ({ value: tag, label: nativeName(tag) }))];
    const focusSearch = () => search_box?.querySelector('input')?.focus();

    const TABS = $derived([
        sv.view === 'templates' ? { value: 'row', label: t('Template'), icon: 'lucide:layout-template' }
            : sv.view === 'tags' ? { value: 'row', label: t('Tag'), icon: 'lucide:tag' }
            : { value: 'row', label: t('Page'), icon: 'lucide:file' }
    ]);
    const SEARCH = $derived(({ pages: t('Search pages'), posts: t('Search posts'), tags: t('Search tags'), templates: t('Search templates') }) as Record<string, string>);

</script>

<svelte:window onkeydown={(e) => keydown(sv, e, focusSearch)} />

<AreaHeader {area} menus={() => headerMenus(sv)}>
    {#snippet left()}
        {#if sv.site && !space.writing}
            {#if sv.view === 'pages'}
                <Button size="xs" compact variant="ghost" icon="lucide:file-plus" tooltip={tip('A Page of this site, a draft until it’s published ({key})', { key: t('C', null, 'key') })} onclick={() => void sv.newPage()}>{t('New Page')}</Button>
            {:else if sv.view === 'posts'}
                <Button size="xs" compact variant="ghost" icon="lucide:file-pen-line" tooltip={tip('New post ({key})', { key: t('C', null, 'key') })} onclick={() => void sv.newPost()}>{newPostLabel(sv)}</Button>
            {:else if sv.view === 'templates'}
                <Button size="xs" compact variant="ghost" icon="lucide:layout-template" tooltip={tip('A web template, opened in the Layout Editor ({key})', { key: t('C', null, 'key') })} onclick={() => void sv.newTemplate()}>{t('New Web Template')}</Button>
            {/if}
        {/if}
    {/snippet}
    {#snippet centre()}
        <div class="se-tools">
            <DataBlockSelector
                icon="lucide:globe"
                noun={t('site')}
                heading={t('Sites')}
                browser={() => browseMenu(sv)}
                onbrowse={() => void loadSites()}
                name={sv.site?.name}
                onrename={(n) => sv.site && void updateSite(sv.site, { name: n }, t('Rename Site'))}
                onnew={() => void sv.newSite()}
                new_title={tip('New Site')}
            />
            {#if place.project || sv.languages.length}
                {@const lang = sv.language !== EVERY_LANGUAGE ? nativeName(sv.language) : ''}
                <FilterButton active={!!space.all_projects || !!lang} label={[space.all_projects ? t('All Projects') : '', lang].filter(Boolean).join(', ')}
                    onreset={() => { space.all_projects = false; space.language = EVERY_LANGUAGE; }}>
                    {#if sv.languages.length}
                        <Select compact label={t('Language')} value={sv.language} options={languageOptions(sv.languages)} onchange={(o) => { if (o) space.language = o.value; }} />
                    {/if}
                    {#if place.project}
                        <ProjectFilter checked={!!space.all_projects} onchange={(c) => (space.all_projects = c)} />
                    {/if}
                </FilterButton>
            {/if}
            {#if sv.site && !space.writing && sv.view !== 'settings'}
                <div class="se-search" bind:this={search_box}>
                    <SearchInput compact aria_label={SEARCH[sv.view]} bind:value={space.query} />
                </div>
            {/if}
        </div>
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            toolbar={sv.site ? { shown: space.toolbar, onclick: () => (space.toolbar = !space.toolbar), label: t('Views'), tooltip: tip('Views ({key})', { key: t('T', null, 'key') }) } : undefined}
            sidebar={{ shown: space.sidebar && sv.view !== 'settings', disabled: sv.view === 'settings', onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="se">
    {#if space.toolbar && sv.site}
        <EditorToolbar {area} width="11rem" label={t('Views')} onclose={() => (space.toolbar = false)}>
            <SiteViews {sv} />
        </EditorToolbar>
    {/if}
    <div class="se-main" role="region" aria-label={t('Pages and posts')}>
        {#if !sites.loaded}
            <div class="se-empty"></div>
        {:else if !sv.site}
            <div class="se-empty">
                {#if sites.list.length}
                    <div>{t('This project has no site yet. All Projects, in the header’s filters, lists every site.')}</div>
                {:else}
                    <div>{t('No sites yet. A site is pages people outside JIG can read: a blog, or a website of your own.')}</div>
                {/if}
                <div class="se-starts">
                    <Button variant="solid" icon="lucide:layout-template" tooltip={simpleSiteAbout()} onclick={() => void sv.newSite('simple')}>{t('New Simple Site')}</Button>
                    <Button variant="outline" icon="lucide:plus" tooltip={tip('A site with nothing in it yet: its templates made by hand')} onclick={() => void sv.newSite()}>{t('New Site')}</Button>
                </div>
            </div>
        {:else if space.writing && sv.draft}
            <PostWriter {sv} draft={sv.draft} />
        {:else if sv.view === 'settings'}
            <SiteSettings {sv} site={sv.site} />
        {:else if sv.view === 'templates'}
            <TemplateRows {sv} />
        {:else if sv.view === 'tags'}
            <TagRows {sv} />
        {:else}
            <SiteRows {sv} />
        {/if}
    </div>
    <!-- Settings is a page of its own: the sidebar has nothing of it, so it's shown again on leaving. -->
    {#if space.sidebar && sv.site && sv.view !== 'settings'}
        <EditorSidebar {area} tabs={TABS} tab="row" ontab={() => {}} onclose={() => (space.sidebar = false)}>
            {#if sv.view === 'templates'}
                {#if sv.template}
                    <TemplateFields {sv} site={sv.site} row={sv.template} />
                {:else}
                    <div class="se-muted">{t('Select a template to see what the site draws in it.')}</div>
                {/if}
            {:else if sv.view === 'tags'}
                {#if sv.tag}
                    <TagFields {sv} site={sv.site} row={sv.tag} />
                {:else}
                    <div class="se-muted">{t('Select a tag to see its posts and templates.')}</div>
                {/if}
            {:else if sv.row}
                <RowFields {sv} site={sv.site} row={sv.row} />
            {:else}
                <div class="se-muted">{t('Select a page or post to see and change it.')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

<SiteDialogs {sv} />

<style>

    .se {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .se-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        overflow:       auto;
    }

    .se-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .se-search { min-width: 10rem; }

    .se-empty {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        flex:            1;
        padding:         var(--space-lg);
        color:           var(--colour-text-secondary);
        text-align:      center;
    }

    .se-starts {
        display:         flex;
        flex-wrap:       wrap;
        justify-content: center;
        gap:             var(--space-xs);
    }

    .se-muted { color: var(--colour-text-secondary); }

</style>
