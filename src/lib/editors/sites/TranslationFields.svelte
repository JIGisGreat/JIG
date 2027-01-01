<!-- A Page's or a post's language in the Sites editor's sidebar, in a site of more than one
     language (docs/editors/sites/list-and-sidebar.md#languages): its Language, and the original
     it's a translation of, each a Set Translation and an undo step; and its other versions, each
     chosen by a click. A published one's language is where it's published, so it's unpublished
     to change it. -->
<script lang="ts">

    import { nativeName, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import { targetOf, translationsOf, type SiteRow } from './site-rows.ts';
    import type { SiteInfo } from './sites.svelte.ts';
    import { setTranslation } from './translations.svelte.ts';
    import type { SitesView } from './sites-view.svelte.ts';

    interface Props {
        sv:   SitesView;
        site: SiteInfo;
        row:  SiteRow;
    }

    let { sv, site, row }: Props = $props();

    const target = $derived(targetOf(row));
    const group = $derived(translationsOf(site, sv.all, row));
    /** Whether others are translations of it, so it can't be another's. */
    const original = $derived(Object.values(site.translations ?? {}).some((v) => v.of === target));
    const published = $derived(row.status === 'published' || row.status === 'unlisted');
    // Those its group has already are greyed, each naming the version.
    const language_options = $derived(sv.languages.map((tag) => {
        const other = group.others.find((r) => r.language === tag);
        return other && tag !== row.language
            ? { value: tag, label: nativeName(tag), disabled: true, description: sv.title(other) || t('(No title)') }
            : { value: tag, label: nativeName(tag) };
    }));
    // The originals it could be a translation of: Pages for a Page, its type's posts for a post,
    // those of no other's whose group has none in its language.
    const original_options = $derived.by(() => {
        const found = sv.all.filter((r) => {
            if (r.kind !== row.kind || r.type !== row.type || targetOf(r) === target || site.translations?.[targetOf(r)]?.of) return false;
            if (targetOf(r) === group.of) return true;
            const theirs = [r, ...translationsOf(site, sv.all, r).others];
            return theirs.every((x) => x.language !== row.language || targetOf(x) === target);
        });
        const out = found.map((r) => ({ value: targetOf(r), label: sv.title(r) || t('(No title)'), description: nativeName(r.language) }));
        // One deleted is still what it's a translation of.
        if (group.of && !found.some((r) => targetOf(r) === group.of)) out.push({ value: group.of, label: t('Deleted'), description: '' });
        return [{ value: '', label: t('None'), description: '' }, ...new Map(out.map((o) => [o.value, o])).values()];
    });

</script>

<Select compact label={t('Language')} options={language_options} value={row.language} disabled={published}
    tooltip={published ? tip('Its language is where it’s published: unpublish it to change it') : tip('The language it’s written in: a draft Page moves under its address’s prefix')}
    onchange={(o) => o && o.value !== row.language && void setTranslation(site, target, o.value, group.of, t('Change Language'))} />
<Select compact label={t('Translation Of')} options={original_options} value={group.of} disabled={original}
    tooltip={original ? tip('It has translations of its own') : tip('The original it’s a translation of, which links the two as versions of one')}
    onchange={(o) => o && o.value !== group.of && void setTranslation(site, target, row.language, o.value)} />
{#if group.others.length}
    <div class="tf" role="group" aria-label={t('Other Versions')}>
        <span class="tf-label">{t('Other Versions')}</span>
        {#each group.others as r (r.key)}
            <Button size="xs" compact variant="ghost" icon="lucide:languages" tooltip={nativeName(r.language)}
                onclick={() => Object.assign(sv.space, { selected: r.key, picked: [] })}>
                <span translate="no">{sv.title(r) || t('(No title)')} · {nativeName(r.language)}</span>
            </Button>
        {/each}
    </div>
{/if}

<style>

    .tf {
        display:   flex;
        flex-wrap: wrap;
        align-items: center;
        gap:       var(--space-2xs);
    }

    .tf-label { color: var(--colour-text-secondary); }

</style>
