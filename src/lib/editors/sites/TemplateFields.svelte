<!-- The Sites editor's sidebar in the Templates view (docs/editors/sites/the-editor.md#views): the
     template selected, what of the site is drawn in it, and Open in Layout Editor; whether it's the
     site's Page, Post or Tag Template, each an Update Site and an undo step. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import { unsavedLayout } from '../layout/layouts.svelte.ts';
    import type { TemplateRow } from './site-templates.ts';
    import { updateSite, type SiteInfo } from './sites.svelte.ts';
    import type { SitesView } from './sites-view.svelte.ts';

    interface Props {
        sv:   SitesView;
        site: SiteInfo;
        row:  TemplateRow;
    }

    let { sv, site, row }: Props = $props();

    const web = $derived(row.type === 'web_template');
    const uses = $derived([
        { field: 'page_template' as const, label: t('The site’s Page Template'), step: t('Change Page Template') },
        { field: 'template' as const, label: t('The site’s Post Template'), step: t('Change Post Template') },
        { field: 'tag_template' as const, label: t('The site’s Tag Template'), step: t('Change Tag Template') },
        { field: 'index_template' as const, label: t('The site’s Index Template'), step: t('Change Index Template') }
    ]);

</script>

<div class="tf nowheel" role="group" aria-label={t('Template')}>
    <div class="tf-title" translate={row.name ? 'no' : undefined}>{row.name || t('Missing')}</div>
    <div class="tf-muted">
        {#if !row.type}
            {t('The site names a template that’s gone: choose another in Settings.')}
        {:else if !web}
            {t('A Document Template, chosen before templates were told apart: it’s kept until another is chosen.')}
        {:else}
            {t('A web template: pages are drawn in it, their own content in its slots.')}
        {/if}
    </div>
    {#each uses as u (u.field)}
        <Checkbox label={u.label} checked={site[u.field] === row.key} disabled={!web && site[u.field] !== row.key}
            onchange={(on) => void updateSite(site, { [u.field]: on ? row.key : null }, u.step)} />
    {/each}
    {#if row.uses.length > uses.filter((u) => site[u.field] === row.key).length}
        <div class="tf-muted">{t('It’s chosen for a post type or a tag too: see Settings.')}</div>
    {/if}
    {#if row.inside.length}
        <div class="tf-muted">{t('Drawn in {names}', { names: row.inside.join(' › ') })}</div>
    {/if}
    {#if row.holds}
        <div class="tf-line">{t(['{n} template is drawn in it', '{n} templates are drawn in it'], { n: row.holds })}</div>
    {/if}
    <div class="tf-line">{t(['{n} Page of its own is drawn in it', '{n} Pages of their own are drawn in it'], { n: row.pages })}</div>
    <div class="tf-line">{t(['{n} post is drawn in it', '{n} posts are drawn in it'], { n: row.posts })}</div>
    {#if unsavedLayout(row.key)}
        <div class="tf-note">{t('It has changes the Layout Editor hasn’t saved: publishing saves them first.')}</div>
    {/if}
    <div class="tf-actions">
        <Button size="xs" compact variant="ghost" icon="lucide:layout-template" disabled={!row.type} tooltip={tip('Open it in the Layout Editor; Back returns')} onclick={() => sv.openTemplate(row)}>{t('Open in Layout Editor')}</Button>
    </div>
</div>

<style>

    .tf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .tf-title { font-weight: var(--font-weight-semibold); }
    .tf-muted { color: var(--colour-text-secondary); }
    .tf-line  { min-height: var(--control-compact-height); display: flex; align-items: center; }

    .tf-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
    }

    .tf-actions {
        display:    flex;
        flex-wrap:  wrap;
        gap:        var(--space-2xs);
        margin-top: var(--space-xs);
    }

</style>
