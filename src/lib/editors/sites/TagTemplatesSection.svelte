<!-- Settings' Tag Templates (docs/editors/sites/settings.md#post-types): tags with templates of
     their own, each its tag page's and its posts', over the site's Tag Template and its post types'
     Post Templates; a tag added by name, and each change the whole list sent with Update Site, an
     undo step (docs/library/sites/posts.md#tag-templates). A tag page's sidebar sets the same. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import SettingsCard from './SettingsCard.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { SiteFields, SiteInfo } from './sites.svelte.ts';
    import { withoutTagTemplate, withTagTemplate } from './post-types.ts';
    import { NONE, templateOptions } from './template-options.ts';

    interface Props {
        site:   SiteInfo;
        change: (changes: SiteFields, name: string) => void;
    }

    let { site, change }: Props = $props();

    const tags = $derived(site.tag_templates ?? []);
    /** A tag being added: it's sent once it has a template. */
    let adding = $state('');

    function set(tag: string, field: 'template' | 'post_template', value: string) {
        change({ tag_templates: withTagTemplate(tags, tag, { [field]: value || null }) }, t('Change Tag’s Template'));
        if (tag === adding) adding = '';
    }

</script>

<SettingsCard title={t('Tag Templates')} description={tip('A tag’s own templates: its page’s, over the Tag Template, and its posts’, over their post type’s Post Template.')}>
    <div class="tt">
        {#each [...tags, ...(adding ? [{ tag: adding, template: null, post_template: null }] : [])] as x (x.tag)}
            <div class="tt-row" role="group" aria-label={x.tag}>
                <div class="tt-tag" translate="no">{x.tag}</div>
                <Select label={t('Tag Page Template')} options={templateOptions(x.template, t('The Site’s'))} value={x.template ?? NONE}
                    onchange={(o) => o && o.value !== (x.template ?? NONE) && set(x.tag, 'template', o.value)} />
                <Select label={t('Its Posts’ Template')} options={templateOptions(x.post_template, t('Their Post Type’s'))} value={x.post_template ?? NONE}
                    onchange={(o) => o && o.value !== (x.post_template ?? NONE) && set(x.tag, 'post_template', o.value)} />
                <Button size="sm" variant="ghost" icon="lucide:trash-2" aria_label={t('Remove')} tooltip={tip('Remove')}
                    onclick={() => (x.tag === adding ? (adding = '') : change({ tag_templates: withoutTagTemplate(tags, x.tag) }, t('Remove Tag Templates')))} />
            </div>
        {/each}
        <TextField label={t('Add a Tag')} placeholder={t('news')} value=""
            helper={tip('A tag to give templates of its own, then choose them')}
            onchange={(e) => (adding = (e.currentTarget as HTMLInputElement).value.trim())}
            onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }} />
    </div>
</SettingsCard>

<style>

    .tt {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .tt-row {
        display:               grid;
        grid-template-columns: minmax(5rem, 8rem) 1fr 1fr auto;
        align-items:           end;
        gap:                   var(--space-sm);
    }

    .tt-tag {
        align-self:  center;
        font-weight: var(--font-weight-semibold);
        overflow-wrap: anywhere;
    }

</style>
