<!-- The Sites editor's Templates view (docs/editors/sites/the-editor.md#views): every web template,
     those the site shown draws in first, each with what it's the site's (its Pages', posts' or tag
     pages' template), the templates it's drawn in
     (docs/library/sites/building-a-site.md#templates-in-templates), and how many of its Pages and
     posts are drawn in it. Double-click or Enter opens one in the Layout Editor; right-click makes
     it one of the site's. A long list draws only the rows in view, as the Pages and Posts lists do.
     -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import ListCell from '#lib/components/ListCell.svelte';
    import ListRow from '#lib/components/ListRow.svelte';
    import ListView from '#lib/components/ListView.svelte';
    import { unsavedLayout } from '../layout/layouts.svelte.ts';
    import type { TemplateRow, TemplateUse } from './site-templates.ts';
    import { templateItems } from './sites-menus.ts';
    import type { SitesView } from './sites-view.svelte.ts';
    import { revealing } from './reveal-row.svelte.ts';
    import { resize, sized } from './site-row-edits.ts';

    interface Props {
        sv: SitesView;
    }

    let { sv }: Props = $props();

    // Name, the list's 1fr, takes twice Used For's and Drawn In's share, so they give way first
    // in a narrow list (half the Sites workspace), as the Pages list's Address and Drawn In do.
    const columns = $derived(sized(sv, 'templates', [
        { key: 'uses', label: t('Used For'), width: 'minmax(5rem, 0.5fr)' },
        { key: 'inside', label: t('Drawn In'), width: 'minmax(5rem, 0.5fr)' },
        { key: 'pages', label: t('Pages'), width: '4rem', align: 'right' as const },
        { key: 'posts', label: t('Posts'), width: '4rem', align: 'right' as const }
    ]));

    const useName = (u: TemplateUse) => ({ page: t('Page Template'), post: t('Post Template'), tag: t('Tag Template'), index: t('Index Template') })[u];
    const named = (r: TemplateRow) => r.name || t('Missing');
    const uses = (r: TemplateRow) =>
        r.uses.length ? listOf(r.uses.map(useName)) : r.pages ? t('Pages of its own') : r.holds ? t(['{n} template is drawn in it', '{n} templates are drawn in it'], { n: r.holds }) : '';

    let list: ListView<TemplateRow> | undefined = $state();
    revealing(() => sv, () => list);

    function click(e: MouseEvent, r: TemplateRow) {
        (e.currentTarget as HTMLElement).focus({ preventScroll: true });
        sv.pk.click(e, r.key);
    }

    function context(e: MouseEvent, r: TemplateRow) {
        e.preventDefault();
        e.stopPropagation();
        sv.pk.under(r.key);
        openContextMenu(e.clientX, e.clientY, templateItems(sv, r), named(r));
    }

</script>

{#if sv.site && !sv.templates.length}
    <div class="tr-empty">{sv.space.query ? t('Nothing matches.') : t('No web templates yet. New Web Template makes one: a header, a footer and slots where each page’s own content goes.')}</div>
{/if}
<ListView label={t('Templates')} name_label={t('Name')} {columns} sorted={() => null} onsort={() => {}} inset="var(--space-sm)"
    onresize={(key, width) => resize(sv, 'templates', { [key]: width })} items={sv.templates} key={(r) => r.key} bind:this={list}>
    {#snippet row(r, i)}
        <ListRow selected={sv.pk.marked.has(r.key)} role="option" aria-selected={sv.pk.marked.has(r.key)} aria-setsize={sv.templates.length} aria-posinset={i + 1} tabindex={0} data-key={r.key}
            onclick={(e) => click(e, r)} ondblclick={() => sv.openTemplate(r)} oncontextmenu={(e) => context(e, r)}>
            <span class="tr-icon" role="img" aria-label={t('Web Template')} data-tooltip={r.type === 'page_template' ? tip('A Document Template, chosen before templates were told apart') : tip('Web Template')}>
                <Icon icon={r.type === 'page_template' ? 'lucide:file-box' : 'lucide:layout-template'} size="1rem" colour="currentColor" />
            </span>
            <ListCell text={named(r)} primary translate={r.name ? 'no' : undefined} />
            <ListCell>
                <div class="tr-uses" class:is-unused={!uses(r)}>{uses(r) || t('Not used here')}</div>
                {#if unsavedLayout(r.key)}
                    <span class="tr-mark" role="img" aria-label={t('Unsaved')} data-tooltip={tip('It has changes the Layout Editor hasn’t saved: publishing saves them first')}><Icon icon="lucide:circle-dot" size="0.8rem" colour="currentColor" /></span>
                {/if}
            </ListCell>
            <ListCell text={r.inside.join(' › ')} translate="no" />
            <ListCell text={r.pages ? String(r.pages) : ''} align="right" />
            <ListCell text={r.posts ? String(r.posts) : ''} align="right" />
        </ListRow>
    {/snippet}
</ListView>

<style>

    .tr-empty {
        padding:    var(--space-lg);
        color:      var(--colour-text-secondary);
        text-align: center;
    }

    .tr-icon,
    .tr-mark {
        display:     flex;
        flex-shrink: 0;
        color:       var(--colour-text-secondary);
    }

    .tr-uses {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .tr-uses.is-unused { color: var(--colour-text-secondary); }

</style>
