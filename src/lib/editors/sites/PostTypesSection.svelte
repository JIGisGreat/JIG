<!-- Settings' Post Types (docs/editors/sites/settings.md#post-types): the site's streams of posts
     beside Posts, each with its name, table, Post Template, address and index page, added, changed
     and taken away, each change the whole list sent with Update Site, an undo step
     (docs/library/sites/posts.md#post-types). The engine makes a new one's id, table and addresses
     from its name, and refuses taking away one with posts published. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import SettingsCard from './SettingsCard.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { PostType } from './site-rows.ts';
    import type { SiteFields, SiteInfo } from './sites.svelte.ts';
    import { changedType, typeClash, withoutType, withType } from './post-types.ts';
    import { NONE, templateOptions } from './template-options.ts';

    interface Props {
        site:   SiteInfo;
        change: (changes: SiteFields, name: string) => void;
        stop:   (e: KeyboardEvent) => void;
    }

    let { site, change, stop }: Props = $props();

    const types = $derived(site.post_types ?? []);
    const FILLED = { slug: '{slug}' };

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const set = (k: PostType, changes: Partial<PostType>, name: string) => change({ post_types: changedType(types, k.id, changes) as PostType[] }, name);
    // Add Post Type asks for the new one's name first, refusing one whose id a type has already.
    let naming = $state(false);
    let name = $state('');
    const clash = $derived(typeClash(types, name));
    const ask = () => { name = ''; naming = true; };
    function add() {
        if (!name.trim() || clash) return;
        naming = false;
        change({ post_types: withType(types, name.trim()) as PostType[] }, t('Add Post Type'));
    }
    const remove = (k: PostType) => change({ post_types: withoutType(types, k.id) as PostType[] }, t('Remove Post Type'));

</script>

<SettingsCard title={t('Post Types')} description={tip('Streams of posts beside Posts, as Projects or Docs: each its own table, address, templates, index page and feed. Tags and the search span them all.')}>
    <div class="pt">
        {#each types as k (k.id)}
            <div class="pt-type" role="group" aria-label={k.name}>
                <div class="pt-grid">
                    <TextField label={t('Name')} value={k.name} onchange={(e) => set(k, { name: text(e) }, t('Rename Post Type'))} onkeydown={stop} />
                    <TextField label={t('Table')} value={k.table} helper={tip('The table in the user database its posts are records of')}
                        onchange={(e) => set(k, { table: text(e) }, t('Change Post Type’s Table'))} onkeydown={stop} />
                    <Select label={t('Post Template')} options={templateOptions(k.template, t('The Site’s'))} value={k.template ?? NONE}
                        helper={tip('The web template its posts are drawn in, unless a post or its tag names its own; with none, the site’s Post Template')}
                        onchange={(o) => o && o.value !== (k.template ?? NONE) && set(k, { template: o.value || null }, t('Change Post Template'))} />
                    <TextField label={t('Post Address')} value={k.address} placeholder={t('/{id}/{slug}/', { id: k.id, slug: '{slug}' })}
                        helper={tip('Where a post of it with no address of its own is published: {year}, {month}, {day} and {slug} filled in', { ...FILLED, year: '{year}', month: '{month}', day: '{day}' })}
                        onchange={(e) => set(k, { address: text(e) }, t('Change Post Address'))} onkeydown={stop} />
                    <Select label={t('Index Template')} options={templateOptions(k.index_template)} value={k.index_template ?? NONE}
                        helper={tip('The web template of the page listing its posts, given Posts and Type; with none, there’s none')}
                        onchange={(o) => o && o.value !== (k.index_template ?? NONE) && set(k, { index_template: o.value || null }, t('Change Index Template'))} />
                    <TextField label={t('Index Address')} value={k.index_address} placeholder={t('/{id}/', { id: k.id })}
                        onchange={(e) => set(k, { index_address: text(e) }, t('Change Index Address'))} onkeydown={stop} />
                </div>
                <div class="pt-foot">
                    <span class="pt-hint">{t('Its feed: {file}', { file: `feeds/${k.id}.xml` })}</span>
                    <Button size="sm" variant="ghost" icon="lucide:trash-2" onclick={() => remove(k)}>{t('Remove')}</Button>
                </div>
            </div>
        {/each}
        <div class="pt-foot">
            <Button size="sm" variant="ghost" icon="lucide:plus" onclick={ask}>{t('Add Post Type')}</Button>
            {#if types.length}<span class="pt-hint">{t('Every type’s posts together: {file}', { file: 'feeds/all.xml' })}</span>{/if}
        </div>
    </div>
</SettingsCard>

{#if naming}
    <Modal open title={t('Add Post Type')} size="sm" onclose={() => (naming = false)}>
        <div class="pt-ask">
            <TextField caret label={t('Name')} bind:value={name} placeholder={t('Projects')}
                error={clash ? t('There’s a post type of that name already, or one it would share an address with') : undefined}
                helper={tip('Its table, addresses and feed are made from it, and changed after')}
                onkeydown={(e) => { if (e.key === 'Enter') add(); else stop(e); }} />
        </div>
        {#snippet footer()}
            <Button variant="ghost" onclick={() => (naming = false)}>{t('Cancel')}</Button>
            <Button variant="solid" icon="lucide:plus" disabled={!name.trim() || clash} onclick={add}>{t('Add')}</Button>
        {/snippet}
    </Modal>
{/if}

<style>

    .pt {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .pt-type {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-sm);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-sm);
    }

    .pt-grid {
        display:               grid;
        grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
        align-items:           start;
        gap:                   var(--space-sm);
    }

    .pt-foot {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-xs);
    }

    .pt-ask { display: flex; flex-direction: column; gap: var(--space-sm); }

    /* As the fields' own hints are, wherever it sits. */
    .pt-hint { font-size: var(--font-size-xs); color: var(--colour-text-secondary); }

</style>
