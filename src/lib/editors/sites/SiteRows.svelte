<!-- The Sites editor's list (docs/editors/sites/list-and-sidebar.md#the-list): a row for each post,
     page, tag page, index page and redirect of the site shown, with its address, its status (and
     marks for a post changed since it was published, a page behind what it was drawn from and one
     whose layout has unsaved changes), what it's drawn in and its
     date; sorted by its headings, selected as every list's are. In Pages, each Page under its parent
     Page, as a tree that folds (`page-tree.ts`, docs/editors/sites/list-and-sidebar.md#the-tree),
     flattened into the rows shown, each Page's Order beside it; a Page dragged onto the top or
     bottom of a sibling's row goes before or after it (`site-row-edits.ts`,
     docs/editors/sites/list-and-sidebar.md#order). F2 renames a row in place. A long list draws only
     the rows in view (ListView's `row`), and the row selected is brought into view. Its columns'
     widths are kept per view. In a site of more than one language, each row's language is a badge
     by its title (docs/editors/sites/list-and-sidebar.md#languages). -->
<script lang="ts">

    import { locale, nativeName, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { sortBy, sortedBy } from '#lib/app/list-view.ts';
    import { dropZone } from '#lib/utils/drop_zone.ts';
    import Badge from '#lib/components/Badge.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import ListCell from '#lib/components/ListCell.svelte';
    import ListRow from '#lib/components/ListRow.svelte';
    import ListView from '#lib/components/ListView.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { findLayout, unsavedLayout } from '../layout/layouts.svelte.ts';
    import { canDrop, dropPage, finishRename, orderText, PAGE_DRAG_TYPE, renameKey, resize, sized, typing } from './site-row-edits.ts';
    import { STILL_ICON } from '../layout/page-marks.ts';
    import { stillSays } from './site-words.ts';
    import { pageTemplate } from './page-template.ts';
    import { rowDate, shortTag, type RowKind, type RowStatus, type SiteRow } from './site-rows.ts';
    import { newPostLabel, rowContext } from './sites-menus.ts';
    import type { SitesView } from './sites-view.svelte.ts';
    import { revealing } from './reveal-row.svelte.ts';

    interface Props {
        sv: SitesView;
    }

    let { sv }: Props = $props();

    const sort = $derived(sv.sort);
    const pages = $derived(sv.view === 'pages');
    // The Title keeps its room in a narrow list: Address and Drawn In give way first, to nothing,
    // then Status and Date to what their words need, each cut short with an ellipsis. In Pages,
    // each Page's Order first.
    const columns = $derived(sized(sv, sv.view, [
        ...(pages ? [{ key: 'order', label: t('Order'), width: '3.5rem', align: 'right' as const }] : []),
        { key: 'address', label: t('Address'), width: 'minmax(0, 0.6fr)' },
        { key: 'status', label: t('Status'), width: 'minmax(4.5rem, 7.5rem)' },
        { key: 'layout', label: t('Drawn In'), width: 'minmax(0, 0.6fr)' },
        { key: 'date', label: t('Date'), width: 'minmax(5rem, 7rem)', align: 'right' as const }
    ]));

    const ICONS: Record<RowKind, string> = { page: 'lucide:file', post: 'lucide:file-text', tag: 'lucide:tag', index: 'lucide:list', redirect: 'lucide:corner-down-right' };
    const kindName = (k: RowKind) => ({ page: t('Page'), post: t('Post'), tag: t('Tag Page'), index: t('Index Page'), redirect: t('Redirect') })[k];
    const statusName = (s: RowStatus) =>
        ({ published: t('Published'), unlisted: t('Unlisted'), draft: t('Draft'), scheduled: t('Scheduled'), redirect: t('Redirect') })[s];

    const tree = $derived(sv.tree);

    let list: ListView<SiteRow> | undefined = $state();
    revealing(() => sv, () => list);

    function click(e: MouseEvent, r: SiteRow) {
        if (sv.renaming === r.key) return;
        (e.currentTarget as HTMLElement).focus({ preventScroll: true });
        sv.pk.click(e, r.key);
    }

    // ── Dragging Pages among their siblings ─────────────────────────────────

    let dragging: string | null = null;
    let drop = $state<{ key: string; after: boolean } | null>(null);

    function dragstart(e: DragEvent, r: SiteRow) {
        if (sv.renaming === r.key || !e.dataTransfer) return e.preventDefault();
        dragging = r.key;
        e.dataTransfer.setData(PAGE_DRAG_TYPE, r.key);
        e.dataTransfer.effectAllowed = 'move';
    }

    function dragover(e: DragEvent, r: SiteRow) {
        if (!e.dataTransfer?.types.includes(PAGE_DRAG_TYPE) || !canDrop(sv, dragging, r)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        drop = { key: r.key, after: dropZone(e, false) === 'after' };
    }

    function dropped(e: DragEvent, r: SiteRow) {
        const at = drop;
        const key = e.dataTransfer?.getData(PAGE_DRAG_TYPE);
        drop = null;
        dragging = null;
        if (!at || !key || at.key !== r.key) return;
        e.preventDefault();
        void dropPage(sv, key, r, at.after);
    }

    function dragend() {
        dragging = null;
        drop = null;
    }

</script>

{#if sv.space.query.trim() && !sv.rows.length}
    <div class="sr-empty">{t('Nothing matches.')}</div>
{:else if sv.view === 'pages' && !sv.rows.length}
    <div class="sr-empty">{t('No Pages yet. New Page (C) makes one, a draft of the site, and opens it in the Layout Editor to build; Publish puts it on the site.')}</div>
{:else if sv.posted?.loaded && !sv.rows.length}
    <div class="sr-empty">{t('No posts yet. {action} (C) writes one, a draft until it’s published.', { action: newPostLabel(sv) })}</div>
{/if}
<ListView
    label={t('Pages and posts')}
    name_label={t('Title')}
    name_width={sv.languages.length ? 'minmax(11rem, 1fr)' : 'minmax(8rem, 1fr)'}
    multiselectable
    {columns}
    sorted={(by) => sortedBy(sv.area, sort, by)}
    onsort={(by) => sortBy(sv.area, sort, by)}
    inset="var(--space-sm)"
    onresize={(key, width) => resize(sv, sv.view, { [key]: width })}
    items={sv.rows}
    key={(r) => r.key}
    bind:this={list}
>
    {#snippet row(r, i)}
        {@const title = r.kind === 'redirect' ? t('To {address}', { address: r.to }) : sv.title(r) || t('(No title)')}
        {@const open = !sv.folded.has(r.layout)}
        {@const draggable = pages && r.kind === 'page' && sv.renaming !== r.key}
        <ListRow selected={sv.pk.marked.has(r.key)} role="option" aria-selected={sv.pk.marked.has(r.key)} aria-setsize={sv.rows.length} aria-posinset={i + 1} tabindex={0} data-key={r.key}
            aria-level={tree ? (tree.depth.get(r.key) ?? 0) + 1 : undefined} aria-expanded={tree?.kids.has(r.key) ? open : undefined}
            drop={drop?.key === r.key ? (drop.after ? 'after' : 'before') : undefined} draggable={draggable ? 'true' : undefined}
            ondragstart={(e) => dragstart(e, r)} ondragover={(e) => dragover(e, r)} ondragleave={() => (drop = drop?.key === r.key ? null : drop)}
            ondrop={(e) => dropped(e, r)} ondragend={dragend}
            onclick={(e) => click(e, r)} ondblclick={() => sv.renaming !== r.key && sv.open(r)} oncontextmenu={(e) => rowContext(sv, r, e)}>
            <span class="sr-icon" role="img" aria-label={kindName(r.kind)} data-tooltip={kindName(r.kind)}><Icon icon={ICONS[r.kind]} size="1rem" colour="currentColor" /></span>
            {#if tree}
                <ListCell primary style="padding-inline-start: calc({tree.depth.get(r.key) ?? 0} * (1.5rem + var(--space-2xs)))">
                    {#if tree.kids.has(r.key)}
                        <TreeArrow {open} strong size="1rem" box="1.5rem" tooltip={open ? tip('Fold its subpages (Shift: and theirs)') : tip('Show its subpages (Shift: and theirs)')} ontoggle={(e) => sv.fold(r, e.shiftKey)} />
                    {:else}
                        <TreeArrow open={false} leaf size="1rem" box="1.5rem" />
                    {/if}
                    {@render name(r, title)}
                </ListCell>
            {:else}
                <ListCell primary>{@render name(r, title)}</ListCell>
            {/if}
            {#if pages}<ListCell text={orderText(sv, r)} align="right" />{/if}
            <ListCell text={r.address} translate="no" />
            <ListCell>
                <div class="sr-status is-{r.status}">{statusName(r.status)}</div>
                {#if r.changed}
                    <span class="sr-mark" role="img" aria-label={t('Changed')} data-tooltip={tip('Changed since it was published: Publish Changes draws it again')}><Icon icon="lucide:pencil-line" size="0.8rem" colour="currentColor" /></span>
                {/if}
                {#if r.nowhere}
                    <span class="sr-mark" role="img" aria-label={t('Leads nowhere')} data-tooltip={tip('Nothing is published where it leads now: its page was unpublished. Publish one there, or remove it.')}><Icon icon="lucide:circle-alert" size="0.8rem" colour="currentColor" /></span>
                {/if}
                {#if r.behind}
                    <span class="sr-mark" role="img" aria-label={t('Behind')} data-tooltip={tip('Drawn from a layout, theme or template that’s changed since: Publish Again draws it as they are now')}><Icon icon="lucide:history" size="0.8rem" colour="currentColor" /></span>
                {/if}
                {#if r.kind !== 'redirect' && unsavedLayout(r.layout)}
                    <span class="sr-mark" role="img" aria-label={t('Unsaved')} data-tooltip={tip('Its layout has changes the Layout Editor hasn’t saved: publishing saves them first')}><Icon icon="lucide:circle-dot" size="0.8rem" colour="currentColor" /></span>
                {/if}
                {#if r.page?.still.length}
                    <span class="sr-mark" role="img" aria-label={t('Not usable when published')} data-tooltip={stillSays(r.page.still)}><Icon icon={STILL_ICON} size="0.8rem" colour="currentColor" /></span>
                {/if}
            </ListCell>
            {#if r.kind === 'page'}
                {@const drawn = r.draft ? (pageTemplate(findLayout(r.layout))?.key ?? '') : r.template}
                <ListCell text={drawn ? (findLayout(drawn)?.name ?? '') : t('No template')} translate={drawn ? 'no' : undefined} />{:else}<ListCell text={findLayout(r.layout)?.name ?? ''} translate="no" />{/if}
            <ListCell text={rowDate(r.date, locale())} align="right" />
        </ListRow>
    {/snippet}
</ListView>

{#snippet name(r: SiteRow, title: string)}
    {#if sv.renaming === r.key}
        <div class="sr-rename" {@attach typing}>
            <TextField compact aria_label={t('New name')} bind:value={sv.new_name} onkeydown={(e) => renameKey(sv, e)} onblur={() => void finishRename(sv)} />
        </div>
    {:else}
        <div class="sr-title" translate={r.kind === 'redirect' ? undefined : 'no'}>{title}</div>
    {/if}
    {#if sv.languages.length && r.language}
        <span class="sr-language" translate="no" data-tooltip={nativeName(r.language)} aria-label={t('In {language}', { language: nativeName(r.language) })} role="img">
            <Badge compact text={shortTag(r.language, sv.languages)} colour={r.language === sv.languages[0] ? 'neutral' : 'info'} />
        </span>
    {/if}
{/snippet}

<style>

    .sr-rename {
        flex:      1;
        min-width: 0;
    }

    .sr-empty {
        padding:    var(--space-lg);
        color:      var(--colour-text-secondary);
        text-align: center;
    }


    .sr-title {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .sr-language {
        display:           flex;
        flex-shrink:       0;
        margin-inline-start: var(--space-2xs);
    }

    .sr-icon,
    .sr-mark {
        display:     flex;
        flex-shrink: 0;
        color:       var(--colour-text-secondary);
    }

    .sr-status {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .sr-status.is-published { color: var(--colour-feedback-success); }
    .sr-status.is-scheduled { color: var(--colour-feedback-info); }
    .sr-status.is-draft,
    .sr-status.is-redirect  { color: var(--colour-text-secondary); }

</style>
