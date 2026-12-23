<!-- A Page's own fields in the Sites editor's sidebar
     (docs/editors/sites/list-and-sidebar.md#the-sidebar): its address (a draft's where it'll be
     published, a Set Page's Site; a published one's a Move Page), the site it belongs to (a draft's
     moved to another, or none), its parent, its Order among its siblings (Set Page Order, sent once
     a drag or typing settles), and the web template it's drawn in, its layout's: the site's, No
     Template, or one of its own. Each is an undo step. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { findLayout, layouts, updateLayout } from '../layout/layouts.svelte.ts';
    import { NO_TEMPLATE } from './page-template.ts';
    import { parentChoices } from './page-tree.ts';
    import type { SiteRow } from './site-rows.ts';
    import { findSite, setPageOrder, setPageParent, setPageSite, sites, type SiteInfo } from './sites.svelte.ts';
    import type { SitesView } from './sites-view.svelte.ts';

    interface Props {
        sv:   SitesView;
        site: SiteInfo;
        row:  SiteRow;
    }

    let { sv, site, row }: Props = $props();

    const layout = $derived(findLayout(row.layout));
    const theirs = $derived(findLayout(site.page_template));
    const other = $derived(row.page?.elsewhere ? findSite(row.page.elsewhere) : undefined);
    const site_options = $derived([{ value: '', label: t('None') }, ...sites.list.map((s) => ({ value: s.key, label: s.name }))]);
    const template_options = $derived([
        { value: '', label: theirs ? t('Site’s template: {name}', { name: theirs.name }) : t('Site’s template') },
        { value: NO_TEMPLATE, label: t('No Template') },
        ...layouts.list.filter((w) => w.type === 'web_template').map((w) => ({ value: w.key, label: w.name }))
    ]);

    const parent = $derived(site.parents?.[row.layout] ?? '');
    const parent_options = $derived([
        { value: '', label: t('None (at the top)') },
        ...parentChoices(sv.all, site.parents ?? {}, row.layout).map((r) => ({ value: r.layout, label: r.title || r.address, description: r.address }))
    ]);
    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };
    const was = $derived({ site: site.key, address: row.address });

    // The Order as it's dragged or typed, sent once it rests, one step.
    const kept = $derived(site.order?.[row.layout] ?? 0);
    let shown = $state<number | null>(null);
    let resting: ReturnType<typeof setTimeout> | undefined;
    function order(n: number) {
        shown = n;
        clearTimeout(resting);
        const layout = row.layout;
        resting = setTimeout(() => {
            shown = null;
            if (n !== (site.order?.[layout] ?? 0)) void setPageOrder(site, { [layout]: n }, t('Change Order'));
        }, 500);
    }

    function address(to: string) {
        if (!to.trim() || to === row.address) return;
        if (row.draft) void setPageSite(row.layout, site.key, to, was, t('Change Address'));
        else void sv.move(row, to);
    }

</script>

{#key `${row.key}:${row.address}`}
    <TextField compact label={t('Address')} value={row.address}
        helper={row.draft ? tip('Where it’s published when it is') : tip('Moving it leaves a redirect at the old address')}
        onchange={(e) => address(text(e))} onkeydown={stop} />
{/key}
<Select compact label={t('Site')} options={site_options} value={site.key} disabled={!row.draft}
    tooltip={row.draft ? tip('The site it belongs to: a Page is published in its own site') : tip('Unpublish it to give it to another site')}
    onchange={(o) => o && o.value !== site.key && void setPageSite(row.layout, o.value, '', was, t('Change Page’s Site'))} />
{#if !row.page?.elsewhere}
    <Select compact label={t('Parent')} options={parent_options} value={parent}
        tooltip={tip('The Page it’s under: it moves to its own last part under the parent’s address, with the Pages under it')}
        onchange={(o) => o && o.value !== parent && void setPageParent(site, row.layout, o.value)} />
{/if}
<NumberField compact integer label={t('Order')} value={shown ?? kept} min={-1000000} max={1000000}
    onchange={order} />
{#if other}
    <div class="pf-note">{t('A Page of “{site}”: published here before a Page belonged to one site. It’s kept and drawn again with this site, but published anew only there.', { site: other.name })}</div>
{/if}
{#if layout && !layout.page}
    <Select compact label={t('Template')} options={template_options} value={layout.template ?? ''}
        tooltip={tip('The web template it’s drawn in: its header, footer and menus around it, its own components in the template’s slots')}
        onchange={(o) => o && o.value !== (layout.template ?? '') && void updateLayout(layout, { template: o.value || null }, t('Change Template'))} />
{/if}

<style>

    .pf-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
    }

</style>
