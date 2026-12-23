<!-- The Sites editor's Tag tab (docs/editors/sites/list-and-sidebar.md#the-sidebar): the tag shown
     in Tags. Its name, which renames it in every post that has it (Rename Tag); its tag page's
     address and how many posts have it; and its own templates, its page's and its posts', each over
     the site's and each an Update Site of the site's `tag_templates`
     (docs/library/sites/posts.md#tag-templates); and Delete Tag. Each change is an undo step. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { findLayout, layouts, showLayout } from '../layout/layouts.svelte.ts';
    import { withTagTemplate } from './post-types.ts';
    import { renameTag } from './site-posts.svelte.ts';
    import type { TagRow } from './site-tags.ts';
    import { updateSite, type SiteInfo } from './sites.svelte.ts';
    import type { SitesView } from './sites-view.svelte.ts';
    import { askDeleteTag } from './sites-menus.ts';

    interface Props {
        sv:   SitesView;
        site: SiteInfo;
        row:  TagRow;
    }

    let { sv, site, row }: Props = $props();

    const site_tag = $derived(findLayout(site.tag_template ?? '')?.name);
    const web = $derived(layouts.list.filter((w) => w.type === 'web_template').map((w) => ({ value: w.key, label: w.name })));
    const page_options = $derived([{ value: '', label: site_tag ? t('The Site’s: {name}', { name: site_tag }) : t('The Site’s: None') }, ...web]);
    const post_options = $derived([{ value: '', label: t('Their Post Type’s') }, ...web]);
    const drawn = $derived(row.template ? findLayout(row.template) : undefined);

    /** This tag's templates set, the others' kept; one with neither is taken away. */
    function set(field: 'template' | 'post_template', value: string) {
        void updateSite(site, { tag_templates: withTagTemplate(site.tag_templates ?? [], row.tag, { [field]: value || null }) }, t('Change Tag’s Template'));
    }

    function rename(e: Event) {
        const to = (e.currentTarget as HTMLInputElement).value.trim();
        if (to && to !== row.tag) void renameTag(site, row.tag, to);
    }

    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<div class="tf nowheel" role="group" aria-label={t('Tag')}>
    {#key row.key}
        <TextField compact label={t('Name')} value={row.tag} helper={tip('Renaming it renames it in every post that has it')} onchange={rename} onkeydown={stop} />
    {/key}
    <div class="tf-line"><span class="tf-muted">{t('Address')}</span><span translate="no">{row.address || t('No tag page')}</span></div>
    <div class="tf-line"><span class="tf-muted">{t('Posts')}</span><span>{t(['{n} post, {published} published', '{n} posts, {published} published'], { n: row.posts, published: row.published })}</span></div>
    <Select compact label={t('Tag Page Template')} options={page_options} value={row.own?.template ?? ''}
        helper={tip('The web template this tag’s page is drawn in, over the site’s Tag Template')}
        onchange={(o) => o && o.value !== (row.own?.template ?? '') && set('template', o.value)} />
    <Select compact label={t('Its Posts’ Template')} options={post_options} value={row.own?.post_template ?? ''}
        helper={tip('The web template posts with this tag are drawn in, unless a post names its own')}
        onchange={(o) => o && o.value !== (row.own?.post_template ?? '') && set('post_template', o.value)} />
    <div class="tf-muted">{t('Its page lists the posts with the tag “{tag}”. It follows them: there’s nothing to publish by hand.', { tag: row.tag })}</div>
    {#if row.page?.behind}
        <div class="tf-note">{t('Drawn from a layout, theme or template that’s changed since.')}</div>
    {/if}
    <div class="tf-actions">
        <Button size="xs" compact variant="ghost" icon="lucide:file-text" onclick={() => sv.showTagged(row)}>{t('Show Its Posts')}</Button>
        {#if drawn}
            <Button size="xs" compact variant="ghost" icon="lucide:layout-template" onclick={() => void showLayout(drawn.key)}>{t('Open Template')}</Button>
        {/if}
        {#if row.page?.behind}
            <Button size="xs" compact variant="solid" icon="lucide:refresh-cw" onclick={() => void sv.againTags([row])}>{t('Publish Again')}</Button>
        {/if}
        {#if row.page?.url}
            <Button size="xs" compact variant="ghost" icon="lucide:external-link" onclick={() => window.open(row.page?.url, '_blank', 'noopener')}>{t('View')}</Button>
        {/if}
        <Button size="xs" compact variant="ghost" icon="lucide:trash-2" onclick={() => askDeleteTag(sv, row)}>{t('Delete Tag…')}</Button>
    </div>
</div>

<style>

    .tf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .tf-muted { color: var(--colour-text-secondary); }

    .tf-line {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-height:  var(--control-compact-height);
    }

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
