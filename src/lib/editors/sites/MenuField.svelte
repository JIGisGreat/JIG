<!-- The Settings view's Menu (docs/library/sites/publishing.md#links-to-the-sites-pages): which of
     the site's pages a parameter named Pages lists, for a menu, and in what order, each moved up or
     down or removed, and one added from its pages, drafts too, listed once they're published. With
     none, Pages lists every Page by address. Each change is an Update Site and an undo step. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import { moved } from '#lib/graph/list-items.ts';
    import { choicesIn } from './page-links.ts';
    import { updateSite, type SiteInfo } from './sites.svelte.ts';

    interface Props {
        site:     SiteInfo;
        /** Its Add as a panel's compact field; false on a page-wide form. */
        compact?: boolean;
    }

    let { site, compact = true }: Props = $props();

    const menu = $derived(site.menu ?? []);
    const choices = $derived(choicesIn([site], (where) => t('Draft, {where}', { where })));
    const named = (target: string) => choices.find((o) => o.value === target);
    const left = $derived(choices.filter((o) => !menu.includes(o.value)));

    const set = (next: string[], name: string) => void updateSite(site, { menu: next }, name);

</script>

<div class="mf" role="group" aria-label={t('Menu')}>
    {#if !menu.length}
        <div class="mf-muted">{t('Pages lists every Page, by address. Add pages here to choose which, and their order.')}</div>
    {/if}
    {#each menu as target, i (target)}
        {@const o = named(target)}
        <div class="mf-row">
            <div class="mf-name" translate="no" data-tooltip={o?.description ?? tip('Not published: left out until it is')}>{o?.label ?? t('Not published')}</div>
            <Button size="xs" variant="ghost" icon="lucide:arrow-up" tooltip={tip('Move Up')} disabled={i === 0} onclick={() => set(moved(menu, i, -1), t('Move in Menu'))} />
            <Button size="xs" variant="ghost" icon="lucide:arrow-down" tooltip={tip('Move Down')} disabled={i === menu.length - 1} onclick={() => set(moved(menu, i, 1), t('Move in Menu'))} />
            <Button size="xs" variant="ghost" icon="lucide:x" tooltip={tip('Remove')} onclick={() => set(menu.filter((x) => x !== target), t('Remove from Menu'))} />
        </div>
    {/each}
    <Select {compact} label={t('Add')} options={left} value="" placeholder={left.length ? t('A page…') : t('No other page')} disabled={!left.length}
        onchange={(o) => o && set([...menu, o.value], t('Add to Menu'))} />
</div>

<style>

    .mf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .mf-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .mf-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .mf-muted { color: var(--colour-text-secondary); }

</style>
