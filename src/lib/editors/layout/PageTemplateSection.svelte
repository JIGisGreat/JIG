<!-- The Layout tab's Site and Template, for a Page (docs/library/sites/building-a-site.md#slots):
     the site it belongs to (a draft's given to another, a Set Page's Site), and the Web Template
     it's drawn in, its own, No Template, or else its site's Page Template, with Open, which shows
     the template here (Back returns). Each change is an undo step. A Page with a page size isn't
     drawn in one. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import { NO_TEMPLATE, siteOfPage } from '#lib/editors/sites/page-template.ts';
    import { setPageSite, sites } from '#lib/editors/sites/sites.svelte.ts';
    import { findLayout, layouts, showLayout, updateLayout, type LayoutInfo } from './layouts.svelte.ts';

    interface Props {
        widget: LayoutInfo;
    }

    let { widget }: Props = $props();

    const site = $derived(siteOfPage(widget.key));
    const theirs = $derived(findLayout(site?.page_template));
    const options = $derived([
        { value: '', label: theirs ? t('Site’s template: {name}', { name: theirs.name }) : t('Site’s template') },
        { value: NO_TEMPLATE, label: t('No Template') },
        ...layouts.list.filter((l) => l.type === 'web_template').map((l) => ({ value: l.key, label: l.name })),
        ...(widget.template && widget.template !== NO_TEMPLATE && !layouts.list.some((l) => l.key === widget.template && l.type === 'web_template') ? [{ value: widget.template, label: t('Missing') }] : [])
    ]);
    const drawnIn = $derived(widget.template === NO_TEMPLATE ? null : (widget.template ?? theirs?.key ?? null));
    /** A Page published in its site keeps it until it's unpublished there. */
    const draft = $derived(site?.drafts?.find((d) => d.layout === widget.key));
    const published = $derived(!!site && !draft);
    const site_options = $derived([{ value: '', label: t('None') }, ...sites.list.map((s) => ({ value: s.key, label: s.name }))]);

</script>

<div class="pt-section">{t('Site')}</div>
<Select compact label={t('Site')} options={site_options} value={site?.key ?? ''} disabled={published}
    tooltip={published ? tip('Published in its site: unpublish it there to give it to another') : tip('The site it belongs to, a draft there until it’s published')}
    onchange={(o) => o && o.value !== (site?.key ?? '') && void setPageSite(widget.key, o.value, '', { site: site?.key ?? '', address: draft?.address ?? '' }, t('Change Page’s Site'))} />
<div class="pt-section">{t('Template')}</div>
{#if widget.page}
    <div class="pt-muted">{t('None: a page with a page size isn’t drawn in a web template, which flows.')}</div>
{:else}
    <div class="pt-row">
        <Select compact label={t('Template')} {options} value={widget.template ?? ''} tooltip={tip('The web template it’s drawn in: its header, footer and menus around it, its own components in the template’s slots')}
            onchange={(o) => o && o.value !== (widget.template ?? '') && void updateLayout(widget, { template: o.value || null }, t('Change Template'))} />
        <Button size="sm" variant="ghost" icon="lucide:external-link" aria_label={t('Open')} tooltip={tip('Open its template here; Back returns')} disabled={!drawnIn || !findLayout(drawnIn)} onclick={() => drawnIn && void showLayout(drawnIn)} />
    </div>
    <div class="pt-muted">{t('Its own components fill the template’s slots: each names its slot in its Component tab, and one naming none fills Content.')}</div>
{/if}

<style>

    .pt-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .pt-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .pt-row > :global(:first-child) { flex: 1; min-width: 0; }

    .pt-muted { color: var(--colour-text-tertiary); }

</style>
