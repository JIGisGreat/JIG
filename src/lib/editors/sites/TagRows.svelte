<!-- The Sites editor's Tags view (docs/editors/sites/the-editor.md#views): every tag the site's
     posts name (`site-tags.ts`), with its tag page's address, how many posts have it and how many
     of them are published, and the web template its page is drawn in, its own or the site's.
     Double-click or Enter shows its posts; F2 or Rename renames it in every post; right-click has
     what acts on it. A long list draws only the rows in view, as the other lists do, and its
     columns' widths are kept. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import ListCell from '#lib/components/ListCell.svelte';
    import ListRow from '#lib/components/ListRow.svelte';
    import ListView from '#lib/components/ListView.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { findLayout } from '../layout/layouts.svelte.ts';
    import type { TagRow } from './site-tags.ts';
    import { finishRename, renameKey, resize, sized, typing } from './site-row-edits.ts';
    import { tagItems } from './sites-menus.ts';
    import type { SitesView } from './sites-view.svelte.ts';
    import { revealing } from './reveal-row.svelte.ts';

    interface Props {
        sv: SitesView;
    }

    let { sv }: Props = $props();

    // The name takes the list's 1fr, Address and Template giving way first in a narrow list.
    const columns = $derived(sized(sv, 'tags', [
        { key: 'address', label: t('Address'), width: 'minmax(0, 0.6fr)' },
        { key: 'posts', label: t('Posts'), width: '4rem', align: 'right' as const },
        { key: 'published', label: t('Published'), width: '5.5rem', align: 'right' as const },
        { key: 'template', label: t('Template'), width: 'minmax(0, 0.6fr)' }
    ]));

    let list: ListView<TagRow> | undefined = $state();
    revealing(() => sv, () => list);

    function click(e: MouseEvent, r: TagRow) {
        if (sv.renaming === r.key) return;
        (e.currentTarget as HTMLElement).focus({ preventScroll: true });
        sv.pk.click(e, r.key);
    }

    function context(e: MouseEvent, r: TagRow) {
        e.preventDefault();
        e.stopPropagation();
        sv.pk.under(r.key);
        openContextMenu(e.clientX, e.clientY, tagItems(sv, r), r.tag);
    }

    const template = (r: TagRow) => (r.template ? (findLayout(r.template)?.name ?? '') : t('None'));

</script>

{#if sv.site && !sv.tags.length}
    <div class="tg-empty">{sv.space.query ? t('Nothing matches.') : t('No tags yet. A post’s tags are set in its sidebar; each tag is listed here once a post has it.')}</div>
{/if}
<ListView label={t('Tags')} name_label={t('Tag')} name_width="minmax(6rem, 1fr)" multiselectable {columns} sorted={() => null} onsort={() => {}} inset="var(--space-sm)"
    onresize={(key, width) => resize(sv, 'tags', { [key]: width })} items={sv.tags} key={(r) => r.key} bind:this={list}>
    {#snippet row(r, i)}
        <ListRow selected={sv.pk.marked.has(r.key)} role="option" aria-selected={sv.pk.marked.has(r.key)} aria-setsize={sv.tags.length} aria-posinset={i + 1} tabindex={0} data-key={r.key}
            onclick={(e) => click(e, r)} ondblclick={() => sv.renaming !== r.key && sv.showTagged(r)} oncontextmenu={(e) => context(e, r)}>
            <span class="tg-icon" role="img" aria-label={t('Tag')}><Icon icon="lucide:tag" size="1rem" colour="currentColor" /></span>
            <ListCell primary>
                {#if sv.renaming === r.key}
                    <div class="tg-rename" {@attach typing}>
                        <TextField compact aria_label={t('New name')} bind:value={sv.new_name} onkeydown={(e) => renameKey(sv, e)} onblur={() => void finishRename(sv)} />
                    </div>
                {:else}
                    <div class="tg-name" translate="no">{r.tag}</div>
                {/if}
            </ListCell>
            <ListCell text={r.address} translate="no" data-tooltip={r.address ? undefined : tip('No tag page: it has one while a published post has the tag and there’s a Tag Template')} />
            <ListCell text={String(r.posts)} align="right" />
            <ListCell text={String(r.published)} align="right" />
            <ListCell text={template(r)} translate={r.template ? 'no' : undefined} />
        </ListRow>
    {/snippet}
</ListView>

<style>

    .tg-empty {
        padding:    var(--space-lg);
        color:      var(--colour-text-secondary);
        text-align: center;
    }

    .tg-icon {
        display:     flex;
        flex-shrink: 0;
        color:       var(--colour-text-secondary);
    }

    .tg-name {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .tg-rename {
        flex:      1;
        min-width: 0;
    }

</style>
