<!-- The Sites editor's Page tab (docs/editors/sites/list-and-sidebar.md#the-sidebar): the row
     shown. A post's fields are its record's (its draft, `post-draft.svelte.ts`), its address a Move
     Post and its visibility, once it's published, a Set Visibility; a page's address is a Move
     Page, a draft Page's and its site a Set Page's Site, and a Page's template its layout's
     (./PageFields.svelte); its layout and theme are the Layout Editor's to change. Each change is
     an undo step. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Select from '#lib/components/Select.svelte';
    import TagInput from '#lib/components/TagInput.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { editedName, findLayout, layouts, showLayout, unsavedLayout } from '../layout/layouts.svelte.ts';
    import { findTheme } from '../theme/themes.svelte.ts';
    import { DEFAULT_THEME } from '../theme/theme-view.svelte.ts';
    import { showDoc } from '../docs/docs.svelte.ts';
    import { stillNote } from './site-words.ts';
    import type { SiteRow } from './site-rows.ts';
    import type { SiteInfo } from './sites.svelte.ts';
    import type { SitesView } from './sites-view.svelte.ts';
    import ListPageFields from './ListPageFields.svelte';
    import PageFields from './PageFields.svelte';
    import PostParameters from './PostParameters.svelte';
    import TranslationFields from './TranslationFields.svelte';
    import WhenField from './WhenField.svelte';

    interface Props {
        sv:   SitesView;
        site: SiteInfo;
        row:  SiteRow;
    }

    let { sv, site, row }: Props = $props();

    // Only once its record is read: typed into before, a field's change had nowhere to go.
    const draft = $derived(row.kind === 'post' && sv.draft?.id === row.key && sv.draft.record ? sv.draft : null);
    const out = $derived(row.status === 'published' || row.status === 'unlisted');
    const layout = $derived(findLayout(row.layout));
    /** The Web Template a Page was drawn in (docs/library/sites/building-a-site.md#slots). */
    const template = $derived(row.template ? findLayout(row.template) : undefined);
    /** The theme a page is drawn in, and where it comes from. */
    const look = $derived.by(() => {
        if (layout?.theme) return t('{theme}, the layout’s', { theme: findTheme(layout.theme)?.name ?? layout.theme });
        if (site.theme) return t('{theme}, the site’s', { theme: findTheme(site.theme)?.name ?? site.theme });
        // The built-in theme's name, as the theme list shows it: a theme's name isn't translated.
        return findTheme(DEFAULT_THEME)?.name ?? 'JIG Default';
    });
    const templates = $derived([
        { value: '', label: t('Default') },
        ...layouts.list.filter((w) => w.type === 'web_template').map((w) => ({ value: w.key, label: w.name }))
    ]);

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter' && (e.currentTarget as HTMLElement).tagName === 'INPUT') (e.currentTarget as HTMLInputElement).blur();
    };

    function visibility(v: string) {
        const unlisted = v === 'unlisted';
        if (row.page) void sv.visibility([row], unlisted);
        else draft?.set('unlisted', unlisted, true);
    }

</script>

<div class="rf nowheel" role="group" aria-label={t('Page')}>
    {#if row.kind === 'redirect'}
        <div class="rf-line" translate="no">{row.address} → {row.to}</div>
        <div class="rf-muted">{t('A page moved from here: the public server sends readers on with a 301.')}</div>
        {#if row.nowhere}
            <div class="rf-note">{t('Nothing is published where it leads now: its page was unpublished. Publish one there, or remove this.')}</div>
        {/if}
        <div class="rf-actions"><Button size="xs" compact variant="ghost" icon="lucide:circle-off" onclick={() => sv.askUnpublish([row])}>{t('Remove')}</Button></div>
    {:else}
        {#if draft}
            {#key row.key}
                <TextField compact label={t('Title')} value={draft.fields.title} oninput={(e) => draft.set('title', text(e))} onkeydown={stop} />
            {/key}
        {:else}
            <div class="rf-title" translate="no">{(row.kind === 'page' ? editedName(row.layout) : undefined) || row.title}</div>
        {/if}
        {#if row.kind === 'page'}
            <PageFields {sv} {site} {row} />
        {:else}
            {#key `${row.key}:${row.address}`}
                <TextField compact label={t('Address')} value={row.address} disabled={row.kind === 'tag' || row.kind === 'index'} placeholder={t('Its post type’s address when published')}
                    helper={out ? tip('Moving it leaves a redirect at the old address') : undefined}
                    onchange={(e) => void sv.move(row, text(e))} onkeydown={stop} />
            {/key}
        {/if}
        {#if sv.languages.length && (row.kind === 'post' || (row.kind === 'page' && !row.page?.elsewhere))}
            {#key row.key}
                <TranslationFields {sv} {site} {row} />
            {/key}
        {/if}
        {#if !row.draft}
            <SegmentedControl compact aria_label={t('Visibility')} value={(row.page ? row.page.unlisted : draft?.fields.unlisted) ? 'unlisted' : 'public'}
                options={[{ value: 'public', label: t('Public') }, { value: 'unlisted', label: t('Unlisted') }]} onchange={visibility} />
        {/if}

        {#if draft}
            <Select compact label={t('Template')} options={templates} value={draft.fields.template ? (findLayout(draft.fields.template)?.key ?? draft.fields.template) : ''}
                helper={tip('Default: its first tag’s own post template, else its post type’s, else the site’s Post Template')}
                onchange={(o) => o && draft.set('template', o.value, true)} />
            <WhenField label={t('Date')} value={draft.fields.date} onchange={(iso) => draft.set('date', iso, true)} />
            <TagInput compact window_undo label={t('Tags')} value={draft.fields.tags} onchange={(tags) => draft.set('tags', tags, true)} />
            {#key row.key}
                <TextArea compact label={t('Summary')} height="4rem" value={draft.fields.summary} oninput={(e) => draft.set('summary', text(e))} onkeydown={stop} />
            {/key}
            {#if row.post?.template}
                <PostParameters {site} {draft} template={row.post.template} />
            {/if}
        {:else}
            <div class="rf-line">
                <span class="rf-muted">{row.kind === 'page' ? t('Layout') : t('Drawn In')}</span>
                <span translate="no">{layout?.name ?? row.layout}</span>
                {#if layout}<Button size="xs" compact variant="ghost" icon="lucide:layout-template" aria_label={t('Open in Layout Editor')} tooltip={tip('Open in Layout Editor')} onclick={() => void showLayout(layout.key)} />{/if}
            </div>
            {#if row.kind === 'page' && row.page}
                <div class="rf-line">
                    <span class="rf-muted">{t('Drawn In')}</span>
                    {#if template}
                        <span translate="no">{template.name}</span>
                        <Button size="xs" compact variant="ghost" icon="lucide:layout-template" aria_label={t('Open in Layout Editor')} tooltip={tip('Open in Layout Editor')} onclick={() => void showLayout(template.key)} />
                    {:else}
                        <span>{t('No template')}</span>
                    {/if}
                </div>
            {/if}
            <div class="rf-line"><span class="rf-muted">{t('Theme')}</span><span translate="no">{look}</span></div>
        {/if}

        {#if row.kind === 'tag' || row.kind === 'index'}
            <ListPageFields {sv} {row} />
        {/if}
        {#if unsavedLayout(row.layout)}
            <div class="rf-note">{t('Its layout has changes the Layout Editor hasn’t saved: publishing saves them first.')}</div>
        {/if}
        {#if row.behind}
            <div class="rf-note">{t('Drawn from a layout, theme or template that’s changed since.')}</div>
        {/if}
        {#if row.page?.still.length}
            <div class="rf-muted">{stillNote(row.page.still)}</div>
            <div><Button size="xs" compact variant="ghost" icon="lucide:book-open" onclick={() => void showDoc('docs/library/sites/forms.md#what-a-visitor-can-use')}>{t('What a Reader Can Use')}</Button></div>
        {/if}

        <div class="rf-actions">
            {#if row.kind === 'post'}
                <Button size="xs" compact variant="ghost" icon="lucide:pencil" onclick={() => sv.open(row)}>{t('Write')}</Button>
                {#if !out || row.changed || row.behind}
                    <Button size="xs" compact variant="solid" icon="lucide:send" onclick={() => void sv.publish(row)}>{out ? t('Publish Changes') : t('Publish')}</Button>
                {/if}
                {#if !out}<Button size="xs" compact variant="ghost" icon="lucide:calendar-clock" onclick={() => (sv.scheduling = row)}>{t('Schedule…')}</Button>{/if}
            {:else if row.draft}
                <Button size="xs" compact variant="solid" icon="lucide:send" onclick={() => void sv.publish(row)}>{t('Publish')}</Button>
                <Button size="xs" compact variant="ghost" icon="lucide:trash-2" onclick={() => sv.askDeletePages([row])}>{t('Delete…')}</Button>
            {:else if row.behind}
                <Button size="xs" compact variant="solid" icon="lucide:refresh-cw" onclick={() => void sv.again([row])}>{t('Publish Again')}</Button>
            {/if}
            {#if row.page?.url}
                <Button size="xs" compact variant="ghost" icon="lucide:external-link" onclick={() => window.open(row.page?.url, '_blank', 'noopener')}>{t('View')}</Button>
            {/if}
            {#if row.kind !== 'tag' && row.kind !== 'index' && (out || row.status === 'scheduled')}
                <Button size="xs" compact variant="ghost" icon="lucide:circle-off" onclick={() => sv.askUnpublish([row])}>{t('Unpublish…')}</Button>
            {/if}
        </div>
    {/if}
</div>

<style>

    .rf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .rf-title { font-weight: var(--font-weight-semibold); }
    .rf-muted { color: var(--colour-text-secondary); }

    .rf-line {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-height:  var(--control-compact-height);
    }

    .rf-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
    }

    .rf-actions {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-2xs);
        margin-top: var(--space-xs);
    }

</style>
