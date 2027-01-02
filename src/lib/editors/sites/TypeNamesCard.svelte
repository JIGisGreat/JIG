<!-- Settings' Names by Language (docs/library/sites/languages.md#a-post-types-name): what each
     post type is called on the pages of each of the site's languages, on its index page, in its
     feed and as Type; each change the whole of `type_names` sent with Update Site, an undo step.
     Another post type's Name is its main language's, so only Posts has a field for that one. -->
<script lang="ts">

    import { nativeName, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import TextField from '#lib/components/TextField.svelte';
    import SettingsCard from './SettingsCard.svelte';
    import { siteTypes } from './site-rows.ts';
    import type { SiteFields, SiteInfo } from './sites.svelte.ts';

    interface Props {
        site:   SiteInfo;
        change: (changes: SiteFields, name: string) => void;
        stop:   (e: KeyboardEvent) => void;
    }

    let { site, change, stop }: Props = $props();

    const fields = $derived(siteTypes(site, t('Posts')).flatMap((k) => [...(k.id === 'posts' ? [site.language ?? ''] : []), ...(site.languages ?? [])].map((tag) => ({ k, tag }))));

    function set(id: string, tag: string, name: string) {
        const all = site.type_names ?? {};
        change({ type_names: { ...all, [id]: { ...all[id], [tag]: name } } }, t('Change Post Type’s Name'));
    }

</script>

<SettingsCard title={t('Names by Language')} description={tip('What each post type is called on each language’s index page and feed, and as Type. Empty, its own name.')}>
    <div class="tn">
        {#each fields as { k, tag } (`${k.id}/${tag}`)}
            <TextField label={t('{type} in {language}', { type: k.name, language: nativeName(tag) })} value={site.type_names?.[k.id]?.[tag] ?? ''} placeholder={k.name}
                onchange={(e) => set(k.id, tag, (e.currentTarget as HTMLInputElement).value)} onkeydown={stop} />
        {/each}
    </div>
</SettingsCard>

<style>

    .tn {
        display:               grid;
        grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
        align-items:           start;
        gap:                   var(--space-sm);
    }

</style>
