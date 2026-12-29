<!-- The Resource Manager (docs/editors/resource-manager.md): everything made in JIG, asset or
     not. Workflows (in the saved workflows, and open ones as they are now), behaviours,
     agents, skills, prompts, dashboards and widgets. On the left (T): All, then each kind, each with the catalogues that
     hold it. Search and the asset filter in the header. In the middle, the chosen kind and catalogue's resources; on the right (N), the
     selected one's name, catalogue and asset metadata. Several are selected as the File Browser
     selects them (`app/select-many.ts`), and its actions act on them all, one undo step. Drag a
     resource onto a catalogue to file it there (the selection with it), or a workflow asset or
     prompt onto a node editor to add it; double-click to open it.
     Shown as thumbnails or a list with columns, sorted by name, type, catalogue, users or when it
     changed, as Blender's File Browser sorts. Pictures dropped on it from this computer are
     imported as images. Its state is a ResourceView (resource-view.svelte.ts). -->
<script lang="ts">

    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { homeAsked, homeDashboard } from '#lib/editors/dashboard/dashboard-home.svelte.ts';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import ProjectFilter from '#lib/app/ProjectFilter.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import ThumbnailSize from '#lib/app/ThumbnailSize.svelte';
    import { tick } from 'svelte';
    import { boxSelect } from '#lib/app/select-many.ts';
    import { reveal } from '#lib/app/grid-keys.ts';
    import { revealing } from './show-resource.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { filtersInHeader, setView } from '#lib/app/interface.svelte.ts';
    import ResourceGrid from './ResourceGrid.svelte';
    import ResourceList from './ResourceList.svelte';
    import ResourcePanel from './ResourcePanel.svelte';
    import CollectionFiles from './CollectionFiles.svelte';
    import CollectionFolders from './CollectionFolders.svelte';
    import { foldersIn } from './collection-folders.ts';
    import ResourceSidebar from './ResourceSidebar.svelte';
    import { keydown, newItems, resourceActions, viewItems } from './resource-menus.ts';
    import { ASSET_FILTERS, refreshResources, ResourceView, type ResourceSpace } from './resource-view.svelte.ts';
    import { followUsers, KINDS } from './resources.svelte.ts';
    import { libraryChoices, THIS_INSTALL } from './library-resources.ts';
    import { deletingSays } from './several.ts';
    import { deleteAsked } from './delete-asked.ts';
    import { history } from '#lib/app/undo.svelte.ts';
    import { uploadImage } from './images.svelte.ts';
    import { FONT_EXTENSIONS, uploadFont } from '#lib/editors/theme/fonts.svelte.ts';
    import { droppedPictures } from '#lib/editors/chat/pictures.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // The area never changes: Area.svelte remakes its editor per area.
    // svelte-ignore state_referenced_locally
    const rv = new ResourceView(area);
    const { space } = rv;

    // Users are read while it's shown, and again when something that can use one changes.
    $effect(() => followUsers());

    // One shown from elsewhere (`showResource`), scrolled to once it's listed and drawn.
    $effect(() => {
        const key = revealing[area.id];
        if (!key || !rv.main || !rv.shown.some((r) => r.key === key)) return;
        delete revealing[area.id];
        void tick().then(() => reveal(rv.main, key));
    });

    const box = boxSelect('data-key', () => space.selected, (keys) => rv.select(keys));

    // Pictures and font files from this computer, dropped to import or add them into the
    // catalogue shown.
    let dropping = $state(false);

    function dragover(e: DragEvent) {
        if (!e.dataTransfer?.types.includes('Files')) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
        dropping = true;
    }

    async function drop(e: DragEvent) {
        if (!e.dataTransfer?.types.includes('Files')) return;
        e.preventDefault();
        dropping = false;
        const here = rv.here();
        const all = [...e.dataTransfer.files];
        const isFont = (f: File) => FONT_EXTENSIONS.some((x) => f.name.toLowerCase().endsWith(x));
        const fonts = all.filter(isFont);
        const files = fonts.length === all.length ? [] : droppedPictures(all.filter((f) => !isFont(f)));
        const keys: string[] = [];
        await history.together(fonts.length && !files.length ? t('Add Font') : t('Import Images'), () => {
            const into = history.into;
            // One at a time, so a family's files join one font.
            const adding = (async () => {
                for (const f of fonts) {
                    const made = await uploadFont(f, here, '', into);
                    if (made && !keys.includes(made.key)) keys.push(made.key);
                }
            })();
            return Promise.all([adding, ...files.map(async (f) => {
                const made = await uploadImage(f, here);
                if (made) keys.push(made.key);
            })]);
        });
        if (keys.length) rv.select(keys);
    }

    const DISPLAYS = $derived([
        { value: 'list', label: t('List'), icon: 'lucide:list' }, { value: 'grid', label: t('Thumbnails'), icon: 'lucide:layout-grid' }
    ]);

</script>

<svelte:window onkeydown={(e) => keydown(rv, e)} />

<AreaHeader {area} menus={() => [{ id: 'new', label: t('New'), items: () => newItems(rv) }, { id: 'resource', label: t('Resource'), items: () => resourceActions(rv), disabled: !rv.chosen.length }, { id: 'view', label: t('View'), items: () => viewItems(rv) }]}>
    {#snippet centre()}
        <div class="rm-tools">
            <div class="rm-library">
                <Select compact aria_label={t('Asset Library')} options={libraryChoices()} value={space.library ?? THIS_INSTALL} onchange={(o) => { if (o) space.library = o.value; }} />
            </div>
            <SearchInput compact aria_label={t('Search resources')} bind:value={space.query} />
            <FilterButton inline={filtersInHeader(area)} active={!!rv.filter_label} label={rv.filter_label} onreset={() => rv.resetFilters()}>
                <SegmentedControl compact options={ASSET_FILTERS} value={rv.asset_filter} onchange={(v) => (space.assets = v as ResourceSpace['assets'])} />
                <Switch compact label={t('Unused Only')} checked={!!space.unused} onchange={(c) => (space.unused = c)} />
                <ProjectFilter checked={!!space.all_projects} onchange={(c) => (space.all_projects = c)} />
                {#if filtersInHeader(area)}
                    <!-- In a row in the header, a toggle per kind, as Blender's header filters are. -->
                    <Button size="xs" compact variant={rv.narrowed ? 'ghost' : 'solid'} icon="lucide:list-checks" aria_label={t('All Kinds')} tooltip={rv.narrowed ? tip('Show every kind') : tip('Hide every kind')} onclick={() => rv.toggleKinds()} />
                    {#each KINDS as k (k.kind)}
                        {@const on = rv.kinds_shown.has(k.kind)}
                        <Button size="xs" compact variant={on ? 'solid' : 'ghost'} icon={k.icon} aria_label={t('Show {kind}', { kind: k.label })} tooltip={tip('Show {kind}', { kind: k.label })} onclick={() => rv.showKind(k.kind, !on)} />
                    {/each}
                {:else}
                    <div class="rm-kinds" role="group" aria-label={t('Kinds')}>
                        <Checkbox compact label={t('All Kinds')} tooltip={rv.narrowed ? tip('Show every kind') : tip('Hide every kind')} checked={!rv.narrowed} onchange={() => rv.toggleKinds()} />
                        <div class="rm-kinds-rule"></div>
                        {#each KINDS as k (k.kind)}
                            <Checkbox compact label={k.label} checked={rv.kinds_shown.has(k.kind)} onchange={(c) => rv.showKind(k.kind, c)} />
                        {/each}
                    </div>
                {/if}
            </FilterButton>
        </div>
    {/snippet}
    {#snippet right()}
        {#if rv.view.display !== 'list'}
            <ThumbnailSize {area} />
        {/if}
        <SegmentedControl compact icon_only options={DISPLAYS} value={rv.view.display === 'list' ? 'list' : 'grid'} onchange={(v) => setView(area, 'display', v)} />
        <Button size="xs" compact variant="ghost" icon="lucide:refresh-cw" aria_label={t('Refresh')} tooltip={tip('Read everything again')} onclick={() => void refreshResources()} />
        <HeaderToggles
            toolbar={{ shown: space.tree, onclick: () => (space.tree = !space.tree), label: t('Catalogues'), tooltip: tip('Catalogues ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="rm">
    {#if space.tree}
        <EditorToolbar {area} width="14rem" label={t('Catalogues')}>
            <ResourcePanel {rv} />
        </EditorToolbar>
    {/if}

    <div
        class="rm-main nowheel"
        class:rm-main--drop={dropping}
        role="presentation"
        bind:this={rv.main}
        {@attach box}
        onclick={(e) => e.target === e.currentTarget && rv.select([])}
        ondragover={dragover}
        ondragleave={(e) => !e.currentTarget.contains(e.relatedTarget as Node | null) && (dropping = false)}
        ondrop={drop}
    >
        <CollectionFolders {rv} />
        {#if rv.shown.length && rv.view.display === 'list'}
            <ResourceList {rv} />
        {:else if rv.shown.length}
            <ResourceGrid {rv} />
        {:else if rv.collection}
            {#if !rv.files.length && !foldersIn(rv).length}
                <div class="rm-empty">
                    <div>{space.query.trim() ? t('Nothing matches.') : t('Nothing in this collection yet.')}</div>
                    <div class="rm-hint">{t('Drag resources onto it, or right-click them or files and use Add to. What you make while it’s active joins it.')}</div>
                </div>
            {/if}
        {:else}
            <div class="rm-empty">
                {#if !rv.items.length}
                    <Icon icon="lucide:library" size="2rem" colour="var(--colour-text-tertiary)" />
                    <div>{t('Nothing here yet.')}</div>
                    <div class="rm-hint">{t('Workflows you save, agents, skills, prompts and images all show here. Use New to make one, or drop pictures here to import them.')}</div>
                {:else if !rv.kinds_shown.size}
                    <div>{t('No kinds are shown: the filter has every one off.')}</div>
                    <Button size="xs" compact variant="ghost" icon="lucide:filter-x" onclick={() => rv.resetFilters()}>{t('Reset Filters')}</Button>
                {:else}
                    <div>{space.query.trim() ? t('Nothing matches.') : rv.filtered.length < rv.items.length ? t('Nothing here with these filters.') : t('Nothing in this catalogue.')}</div>
                    <div class="rm-hint">{t('Drag things onto a catalogue to file them there.')}</div>
                {/if}
            </div>
        {/if}
        <CollectionFiles {rv} />
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'resource', label: t('Resource'), icon: 'lucide:library' }]} onclose={() => (space.sidebar = false)} width="18rem">
            <ResourceSidebar resource={rv.selected} count={rv.chosen.length} onopen={(r) => void rv.open(r)} ondelete={(r) => rv.askDelete(r)} />
        </EditorSidebar>
    {/if}
</div>

{#if rv.confirm_many.length}
    <ConfirmDialog
        open
        title={t(['Delete {n} resource?', 'Delete {n} resources?'], { n: rv.confirm_many.length })}
        description={deletingSays(rv.confirm_many)}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => void rv.reallyDeleteMany()}
        oncancel={() => (rv.confirm_many = [])}
        onclose={() => (rv.confirm_many = [])}
    />
{/if}

{#if rv.confirm}
    {@const confirm = rv.confirm}
    <!-- Home's dashboard asks Home's question here, the only one asked. -->
    {@const home = confirm.dashboard?.key === homeDashboard() ? homeAsked(confirm.name) : null}
    {@const asked = deleteAsked(confirm)}
    <ConfirmDialog
        open
        title={home ? home.title : asked.title}
        description={home ? home.description : asked.description}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => void rv.reallyDelete()}
        oncancel={() => (rv.confirm = null)}
        onclose={() => (rv.confirm = null)}
    />
{/if}

<style>

    .rm {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .rm-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    /* Blender's asset library dropdown, at the start of the header. */
    .rm-library {
        flex-shrink: 0;
        width:       9rem;
    }

    /* A check per kind, one to a row in the filter's panel, under All Kinds. */
    .rm-kinds {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding-top:    var(--space-xs);
    }

    .rm-kinds-rule {
        border-top: var(--border-width-sm) solid var(--colour-border-default);
    }

    .rm-main {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-sm);
    }

    /* Pictures from this computer over it, to import. */
    .rm-main--drop { box-shadow: inset 0 0 0 var(--border-width-md) var(--colour-accent); }

    .rm-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        max-width:      28rem;
        margin:         var(--space-2xl) auto;
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .rm-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
