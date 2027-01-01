<!-- A File Browser showing JIG's trash (docs/editors/file-browser/trash.md#in-the-file-browser):
     what's in it, where each came from and when it was deleted, with Restore, Delete Permanently
     and Empty Trash. Only the rows in view are drawn, so a trash of thousands scrolls as one of
     ten. Its state is the Browser's `TrashView`. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import ListCell from '#lib/components/ListCell.svelte';
    import ListRow from '#lib/components/ListRow.svelte';
    import ListView from '#lib/components/ListView.svelte';
    import type { ListColumn } from '#lib/components/ListView.svelte';
    import PopupMenu from '#lib/components/PopupMenu.svelte';
    import { bytes } from '#lib/utils/bytes.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { Browser } from './browser.svelte.ts';
    import { fmtDate } from './files.svelte.ts';
    import { followTrash, trash } from './trash.svelte.ts';

    interface Props {
        b: Browser;
    }

    let { b }: Props = $props();

    // svelte-ignore state_referenced_locally
    const view = b.trash;

    $effect(() => followTrash());

    const COLUMNS: ListColumn[] = $derived([
        { key: 'from', label: t('Original Folder'), width: '14rem' },
        { key: 'deleted', label: t('Deleted'), width: '7.5rem', align: 'right' },
        { key: 'size', label: t('Size'), width: '5rem', align: 'right' }
    ]);

    const icon = (kind: string) => (kind === 'folder' ? 'lucide:folder' : kind === 'link' ? 'lucide:link' : 'lucide:file');
    function row_key(e: KeyboardEvent) {
        const row = (e.target as HTMLElement).closest<HTMLElement>('[data-path]');
        if (!row || !view.keydown(e, row.dataset.path)) return;
        e.preventDefault();
        e.stopPropagation();
    }

    const count = $derived(view.shown.length);
    const picked = $derived(view.picked);

</script>

<!-- Its rows' keys, wherever the pointer is; the rest are the File Browser's (`view.keydown`). -->
<div class="tl" role="presentation" bind:this={view.root} onkeydown={row_key}>
    <div class="tl-bar">
        <Icon icon="lucide:trash-2" size="1rem" colour="var(--colour-text-secondary)" />
        <div class="tl-note">{t('What you delete in JIG is kept here for {days} days, then deleted for good.', { days: trash.kept_days })}</div>
        <Button size="xs" compact variant="ghost" icon="lucide:undo-2" disabled={!view.selected.length || trash.busy} tooltip={tip('Put what’s selected back where it was')} onclick={() => void view.restore()}>{t('Restore')}</Button>
        <Button size="xs" compact variant="ghost" icon="lucide:trash" disabled={!trash.items.length || trash.busy} tooltip={tip('Delete everything in the trash for good')} onclick={() => view.askEmpty()}>{t('Empty Trash')}</Button>
    </div>

    {#if !count}
        <div class="tl-empty">
            <Icon icon="lucide:trash-2" size="2rem" colour="var(--colour-text-tertiary)" />
            <div>{!trash.loaded ? t('Loading…') : trash.items.length ? t('Nothing matches.') : t('The trash is empty.')}</div>
        </div>
    {:else}
        <ListView
            bind:this={view.list}
            label={t('Trash')}
            multiselectable
            columns={COLUMNS}
            sorted={(by) => view.sorted(by)}
            onsort={(by) => view.sortBy(by)}
            inset="var(--space-2xs)"
            items={view.shown}
            key={(i) => i.id}
        >
            {#snippet row(item, i)}
                {@const selected = picked.has(item.id)}
                <ListRow
                    {selected}
                    data-path={item.id}
                    role="option"
                    aria-selected={selected}
                    aria-setsize={count}
                    aria-posinset={i + 1}
                    tabindex={0}
                    data-tooltip={item.from}
                    onclick={(e) => view.click(e, item)}
                    oncontextmenu={(e) => view.openMenu(e, item)}
                >
                    <Icon icon={icon(item.kind)} size="1rem" colour={item.kind === 'folder' ? 'var(--colour-primary)' : 'currentColor'} />
                    <ListCell primary text={item.name} />
                    <ListCell text={view.place(item.folder)} />
                    <ListCell text={fmtDate(item.deleted)} align="right" />
                    <ListCell text={item.size == null ? '' : bytes(item.size)} align="right" />
                </ListRow>
            {/snippet}
        </ListView>
    {/if}
</div>

{#if view.menu}
    <PopupMenu
        compact
        title={view.menu.item ? (view.selected.length > 1 ? t(['{n} item', '{n} items'], { n: view.selected.length }) : view.menu.item.name) : t('Trash')}
        x={view.menu.x}
        y={view.menu.y}
        items={view.menuItems(view.menu.item)}
        onpick={(item) => view.pickItem(item)}
        onclose={() => (view.menu = null)}
    />
{/if}

{#if view.confirm}
    {@const c = view.confirm}
    {@const named = c.ids.length === 1 ? trash.items.find((i) => i.id === c.ids[0])?.name : undefined}
    <ConfirmDialog
        open
        title={c.all ? t('Empty the trash?') : named ? t('Delete “{name}” permanently?', { name: named }) : t(['Delete {n} item permanently?', 'Delete {n} items permanently?'], { n: c.ids.length })}
        description={c.all ? tip(['The {n} item in the trash is deleted for good. This can’t be undone.', 'The {n} items in the trash are deleted for good. This can’t be undone.'], { n: trash.items.length }) : tip("It doesn’t go to the trash, and this can’t be undone.")}
        variant="danger"
        confirm_label={c.all ? t('Empty Trash') : t('Delete Permanently')}
        onconfirm={() => void view.confirmed()}
        oncancel={() => (view.confirm = null)}
        onclose={() => (view.confirm = null)}
    />
{/if}

<style>

    .tl {
        display:        flex;
        flex-direction: column;
        min-height:     100%;
    }

    .tl-bar {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-2xs) var(--space-xs);
        margin-bottom: var(--space-2xs);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-xs);
    }

    .tl-note {
        flex:      1;
        min-width: 0;
    }

    .tl-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        margin:         var(--space-2xl) auto;
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
    }

</style>
