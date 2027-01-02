<!-- The Sites editor's Settings view (docs/editors/sites/settings.md): the site's own fields as a
     page-wide form (docs/editors/window/forms.md#forms) in cards (./SettingsCard.svelte) under four
     tabs, each change an Update Site and an undo step. Site: its name, address, description and
     Language, its theme and side, its submissions' table, and where it's read. Pages: its Page
     Template and Menu (./MenuField.svelte). Posts: its posts' table, Post Template, Tag Template,
     address and index page, its other post types (./PostTypesSection.svelte), their names in each
     language (./TypeNamesCard.svelte) and its tags' own templates (./TagTemplatesSection.svelte). Sharing: its icon and share picture
     (./SitePictureField.svelte) and its Source Code Link. The templates are web templates, said
     with the site's model (./site-words.ts). A change to the theme or a template says which pages
     it leaves behind, with Publish Them Again. The tab shown is the area's. -->
<script lang="ts">

    import { nativeName, t, textLanguage, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import { engine } from '#lib/app/engine.svelte.ts';
    import Tabs from '#lib/components/Tabs.svelte';
    import SettingsCard from './SettingsCard.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { themes } from '../theme/themes.svelte.ts';
    import { sites, updateSite, type SiteFields, type SiteInfo } from './sites.svelte.ts';
    import type { SitesView } from './sites-view.svelte.ts';
    import MenuField from './MenuField.svelte';
    import PostTypesSection from './PostTypesSection.svelte';
    import SitePictureField from './SitePictureField.svelte';
    import TagTemplatesSection from './TagTemplatesSection.svelte';
    import TypeNamesCard from './TypeNamesCard.svelte';
    import { listOf } from '#lib/utils/list.ts';
    import { NONE, templateOptions as templates } from './template-options.ts';
    import { modelSentence } from './site-words.ts';

    interface Props {
        sv:   SitesView;
        site: SiteInfo;
    }

    let { sv, site }: Props = $props();

    /** The post address's placeholders, named as they're typed. */
    const FILLED = { year: '{year}', month: '{month}', day: '{day}', slug: '{slug}' };
    const theme_options = $derived([{ value: NONE, label: t('None (JIG Default)') }, ...themes.list.map((x) => ({ value: x.key, label: x.name }))]);
    const sides = $derived([{ value: 'light', label: t('Light') }, { value: 'dark', label: t('Dark') }, { value: 'both', label: t('Both') }]);
    const behind = $derived(site.pages.filter((p) => p.behind).length);
    /** A page published in another language keeps the main one as it is. */
    const main_locked = $derived(site.pages.some((p) => !!p.language && p.language !== site.language));

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };
    /** Each refusal draws the fields again, so they show what's saved rather than what was typed. */
    let refused = $state(0);
    const change = (changes: SiteFields, name: string) => void updateSite(site, changes, name).then((done) => void (done || refused++));
    /** Other Languages refused keeps what was typed, so one bad tag doesn't lose the rest. */
    let unsaved_for = $state('');
    const others = (typed: string) => void updateSite(site, { languages: typed.split(/[\s,]+/).filter(Boolean) }, t('Change Other Languages'))
        .then((done) => (unsaved_for = done ? '' : site.key));

    /** The tabs, each a group of cards. */
    const TABS = $derived([
        { value: 'site', label: t('Site') },
        { value: 'pages', label: t('Pages') },
        { value: 'posts', label: t('Posts') },
        { value: 'sharing', label: t('Sharing') }
    ]);
    const tab = $derived(TABS.find((x) => x.value === sv.space.settings_tab)?.value ?? 'site');
    /** The language JIG is shown in, which a site with none is written in. */
    const jig_language = $derived(textLanguage());

</script>

<div class="ss nowheel" role="form" aria-label={t('Site Settings')}>
    <Tabs aria_label={t('Site Settings tabs')} items={TABS} value={tab} onchange={(v) => (sv.space.settings_tab = v)} />
    {#key `${site.key}:${refused}`}
        {#if tab === 'site'}
            <SettingsCard title={t('Site')}>
                <div class="ss-section">
                    <TextField label={t('Name')} value={site.name} onchange={(e) => change({ name: text(e) }, t('Rename Site'))} onkeydown={stop} />
                    <TextField label={t('Address')} placeholder={t('https://mywebsite.com')} value={site.address}
                        helper={tip('Where the public reaches it: for the feed, the sitemap, the share picture and each page’s whole address, which are left out until it’s set')}
                        onchange={(e) => change({ address: text(e) }, t('Change Address'))} onkeydown={stop} />
                    {#if site.same_address?.length}
                        <div class="ss-note" role="alert" data-testid="same-address">
                            <span>{t(['{sites} has this address too: only one of them is read there, so give each its own.', '{sites} have this address too: only one of them is read there, so give each its own.'], { n: site.same_address.length, sites: listOf(site.same_address.map((o) => `“${o.name}”`)) })}</span>
                            {#each site.same_address as other (other.key)}
                                <Button size="xs" compact variant="ghost" icon="lucide:globe" onclick={() => sv.show(other.key)}>{t('Show “{name}”', { name: other.name })}</Button>
                            {/each}
                        </div>
                    {/if}
                    {#each site.nested ?? [] as other (other.key)}
                        <div class="ss-note" role="alert" data-testid="nested-address">
                            <span>{other.within
                                ? t('Its address is inside “{name}”’s, {address}: it’s read there in place of that site’s pages under its path.', { name: other.name, address: other.address })
                                : t('“{name}”’s address, {address}, is inside this one’s: this site’s pages under it aren’t read, as that site is read there.', { name: other.name, address: other.address })}</span>
                            <Button size="xs" compact variant="ghost" icon="lucide:globe" onclick={() => sv.show(other.key)}>{t('Show “{name}”', { name: other.name })}</Button>
                        </div>
                    {/each}
                    <TextArea label={t('Description')} value={site.description} height="4.5rem"
                        helper={tip('What the site is, in a sentence: a page with no description of its own has it, and a link to the site shows it where it’s shared')}
                        onchange={(e) => change({ description: text(e) }, t('Change Description'))} />
                    <TextField label={t('Language')} value={site.language ?? ''} placeholder={jig_language} disabled={main_locked}
                        helper={main_locked ? tip('It can’t change while a page is published in another language: unpublish those first') : tip('The language its pages are written in, a tag such as en-CA or fr, which each page and its feeds say for browsers, search engines and screen readers. Empty, JIG’s: {language}.', { language: `${nativeName(jig_language)} (${jig_language})` })}
                        onchange={(e) => change({ language: text(e) }, t('Change Language'))} onkeydown={stop} />
                    <TextField label={t('Other Languages')} value={(site.languages ?? []).join(', ')} placeholder={t('fr, pt-BR')}
                        helper={tip('Its languages beside its main one, tags separated by commas: each one’s pages are under its tag, /fr/about/, and a Page’s or post’s translation is made from its right-click. One with pages can’t be removed.')}
                        error={unsaved_for === site.key ? t('Not saved: see the message, then correct it') : undefined}
                        onchange={(e) => others(text(e))} onkeydown={stop} />
                </div>
            </SettingsCard>

            <SettingsCard title={t('Look')} description={tip('What a page with no theme of its own is drawn in. A change shows on what’s published next.')}>
                <div class="ss-section">
                    <div class="ss-grid">
                        <Select label={t('Theme')} options={theme_options} value={site.theme ?? NONE} onchange={(o) => o && change({ theme: o.value || null }, t('Change Theme'))} />
                        <Select label={t('Side')} options={sides} value={site.side} helper={tip('Both follows each reader’s system, light or dark; a Theme Switch on its pages lets them choose')} onchange={(o) => o && o.value !== site.side && change({ side: o.value as SiteInfo['side'] }, t('Change Side'))} />
                    </div>
                    {#if behind}
                        <div class="ss-note">
                            <div>{t(['{n} page is drawn from what’s changed since.', '{n} pages are drawn from what’s changed since.'], { n: behind })}</div>
                            <Button size="sm" variant="ghost" icon="lucide:refresh-cw" onclick={() => void sv.again(sv.all.filter((r) => r.behind))}>{t('Publish Them Again')}</Button>
                        </div>
                    {/if}
                </div>
            </SettingsCard>

            <SettingsCard title={t('Forms')}>
                <div class="ss-section">
                    <TextField label={t('Submissions')} value={site.submissions} helper={tip('The table what visitors send through its pages’ Forms goes into')}
                        onchange={(e) => change({ submissions: text(e) }, t('Change Submissions Table'))} onkeydown={stop} />
                </div>
            </SettingsCard>

        {:else if tab === 'pages'}
            <SettingsCard title={t('Pages')} description={modelSentence()}>
                <div class="ss-section">
                    <Select label={t('Page Template')} options={templates(site.page_template)} value={site.page_template ?? NONE}
                        helper={tip('The web template its Pages are drawn in, unless a Page names its own or No Template: its slots hold each Page’s own components')}
                        onchange={(o) => o && o.value !== (site.page_template ?? NONE) && change({ page_template: o.value || null }, t('Change Page Template'))} />
                    <div class="ss-sub">{t('Menu')}</div>
                    <div class="ss-hint">{t('What a parameter named Pages lists, for a menu: bind a Link List to it.')}</div>
                    <MenuField {site} compact={false} />
                </div>
            </SettingsCard>

        {:else if tab === 'posts'}
            <SettingsCard title={t('Posts')} description={tip('A post is a record in its table, drawn in a web template when it’s published.')}>
                <div class="ss-section">
                    <TextField label={t('Table')} value={site.posts} helper={tip('The table in the user database its posts are records of')}
                        onchange={(e) => change({ posts: text(e) }, t('Change Posts Table'))} onkeydown={stop} />
                    <div class="ss-grid">
                        <Select label={t('Post Template')} options={templates(site.template)} value={site.template ?? NONE} helper={tip('The web template its posts are drawn in, unless a post names its own')}
                            onchange={(o) => o && o.value !== (site.template ?? NONE) && change({ template: o.value || null }, t('Change Post Template'))} />
                        <Select label={t('Tag Template')} options={templates(site.tag_template)} value={site.tag_template ?? NONE} helper={tip('Each tag’s page, at /tags/<tag>/, listing its posts; with none, there are none')}
                            onchange={(o) => o && o.value !== (site.tag_template ?? NONE) && change({ tag_template: o.value || null }, t('Change Tag Template'))} />
                    </div>
                    <TextField label={t('Post Address')} value={site.post_address} placeholder={t('/{year}/{slug}/', FILLED)}
                        helper={tip('Where a post with no address of its own is published: {year}, {month}, {day} and {slug}, its title, filled in. Posts published already keep theirs.', FILLED)}
                        onchange={(e) => change({ post_address: text(e) }, t('Change Post Address'))} onkeydown={stop} />
                    <div class="ss-grid">
                        <Select label={t('Index Template')} options={templates(site.index_template)} value={site.index_template ?? NONE}
                            helper={tip('The web template of a page listing every post, at its Index Address, given Posts and Type; with none, there’s none')}
                            onchange={(o) => o && o.value !== (site.index_template ?? NONE) && change({ index_template: o.value || null }, t('Change Index Template'))} />
                        <TextField label={t('Index Address')} value={site.index_address} placeholder={t('/posts/')}
                            helper={tip('Where the page listing every post is, once it has an Index Template')}
                            onchange={(e) => change({ index_address: text(e) }, t('Change Index Address'))} onkeydown={stop} />
                    </div>
                </div>
            </SettingsCard>

            <PostTypesSection {site} {change} {stop} />

            {#if site.language}<TypeNamesCard {site} {change} {stop} />{/if}

            <TagTemplatesSection {site} {change} />

        {:else}
            <SettingsCard title={t('Icon and Sharing')} description={tip('What a browser’s tab shows, and what a link to one of its pages shows where it’s shared. Every published page follows a change.')}>
                <div class="ss-section">
                    <div class="ss-grid">
                        <SitePictureField label={t('Icon')} value={site.icon} hint={tip('Shown in a browser’s tab: a square picture, published as a PNG')}
                            onchange={(v) => change({ icon: v }, t('Change Icon'))} />
                        <SitePictureField label={t('Share Image')} value={site.image}
                            hint={site.address ? tip('Shown with a link to its pages; a post’s own image field is over it') : tip('Shown with a link to its pages once the site has its address, which it needs')}
                            onchange={(v) => change({ image: v }, t('Change Share Image'))} />
                    </div>
                </div>
            </SettingsCard>

            <SettingsCard title={t('Source Code')} description={tip('Ends every published page with a small link to where JIG’s source code is. JIG’s licence, the GNU AGPL, asks anyone who changes JIG and lets others use it over a network to offer them its source.')}>
                <div class="ss-section">
                    <Switch label={t('Source Code Link')} checked={site.source_link} disabled={!engine.source}
                        onchange={(on) => on !== site.source_link && change({ source_link: on }, on ? t('Show Source Code Link') : t('Hide Source Code Link'))} />
                    {#if !engine.source}
                        <FieldHint>{t('This JIG has no source address built in, so no link is written (the package’s Source address).')}</FieldHint>
                    {/if}
                </div>
            </SettingsCard>
        {/if}
    {/key}

    {#if tab === 'site'}
        <SettingsCard title={t('Where It’s Read')}>
            <div class="ss-section">
                <div class="ss-where" translate="no">{site.url || t('Nowhere yet: set its address, or turn the public server on')}</div>
                {#if sites.public.error}
                    <div class="ss-where ss-problem" role="alert" translate="no" data-testid="public-server-error">{sites.public.error}</div>
                {/if}
                <div class="ss-where ss-hint" translate="no" data-tooltip={tip('Its folder: a plain static site any web server can serve')}>{site.folder}</div>
            </div>
        </SettingsCard>
    {/if}
</div>

<style>

    .ss {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        width:          100%;
        max-width:      52rem;
        margin:         0 auto;
        padding:        var(--space-md);
        min-width:      0;
        font-size:      var(--font-size-xs);
    }

    .ss-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .ss-grid {
        display:               grid;
        grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
        align-items:           start;
        gap:                   var(--space-sm);
    }

    .ss-note {
        display:        flex;
        flex-wrap:      wrap;
        align-items:    center;
        justify-content: space-between;
        gap:            var(--space-xs);
        padding:        var(--space-xs) var(--space-sm);
        border-radius:  var(--radius-sm);
        background:     color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
    }

    .ss-sub {
        margin-top:  var(--space-xs);
        font-weight: var(--font-weight-semibold);
    }

    .ss-where {
        overflow-wrap: anywhere;
        user-select:   text;
    }

    .ss-problem { color: var(--colour-feedback-error); }

    .ss-hint { color: var(--colour-text-secondary); }

</style>
