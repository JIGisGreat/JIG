<!-- The Edges section of the Database editor's sidebar (docs/editors/database.md#edges): the record's
     edges out and in, each with its table and the record at its other end, a link that shows it.
     A row's menu shows the edge's own record or unrelates the two; Relate… adds one. Read again as
     the database changes. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import { database, edgesOf, unrelateRecords, type DatabaseName, type DbRecord, type Related } from './database.svelte.ts';
    import RelateDialog from './RelateDialog.svelte';

    interface Props {
        id:       string;
        db:       DatabaseName;
        readonly: boolean;
        onfollow: (id: string) => void;
    }

    let { id, db, readonly, onfollow }: Props = $props();

    let open = $state(true);
    let relating = $state(false);
    let found = $state<Related | null>(null);
    let asked = 0;

    $effect(() => {
        void database.changes;
        const n = ++asked;
        edgesOf(id, db).then(
            (r) => { if (n === asked) found = r; },
            () => { if (n === asked) found = null; }
        );
    });

    const tableOf = (rid: string) => rid.slice(0, rid.indexOf(':'));
    const outs = $derived((found?.edges ?? []).filter((e) => e.in === id));
    const ins = $derived((found?.edges ?? []).filter((e) => e.out === id && e.in !== id));

    function items(e: DbRecord) {
        return [
            { id: 'show', label: t('Show Edge'), icon: 'lucide:waypoints', onclick: () => onfollow(e.id) },
            { id: 'copy', label: t('Copy Edge ID'), icon: 'lucide:copy', onclick: () => void navigator.clipboard.writeText(e.id) },
            ...(readonly ? [] : [{ id: 'unrelate', label: t('Unrelate'), icon: 'lucide:unlink', onclick: () => void unrelateRecords(String(e.in), tableOf(e.id), String(e.out)) }])
        ];
    }

</script>

{#snippet row(e: DbRecord, end: string, icon: string)}
    <div class="re-row">
        <div class="re-table" data-tooltip={icon === 'lucide:arrow-right' ? tip('An edge from this record') : tip('An edge to this record')}>
            {tableOf(e.id)}
        </div>
        <div class="re-end">
            <Button size="xs" compact variant="ghost" {icon} tooltip={tip('Show {id}', { id: end })} onclick={() => onfollow(end)}>
                <span class="re-id" translate="no">{end}</span>
            </Button>
        </div>
        <MenuButton size="xs" compact icon="lucide:ellipsis" aria_label={t('Edge menu')} items={() => items(e)} />
    </div>
{/snippet}

<CollapsibleSection compact title={t('Edges')} {open} ontoggle={(o) => (open = o)}>
    <div class="re">
        {#if found && !outs.length && !ins.length}
            <div class="re-muted">{t('No edges to or from this record.')}</div>
        {/if}
        {#each outs as e (e.id)}{@render row(e, String(e.out), 'lucide:arrow-right')}{/each}
        {#each ins as e (e.id)}{@render row(e, String(e.in), 'lucide:arrow-left')}{/each}
        {#if found?.more}
            <div class="re-muted">{t('More edges than shown: Get Related or Query reaches them all.')}</div>
        {/if}
        {#if !readonly}
            <div>
                <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => (relating = true)}>{t('Relate…')}</Button>
            </div>
        {/if}
    </div>
</CollapsibleSection>

{#if relating}
    <RelateDialog {id} onclose={() => (relating = false)} />
{/if}

<style>

    .re {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .re-muted { color: var(--colour-text-tertiary); }

    .re-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .re-table {
        flex:          0 1 auto;
        max-width:     40%;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        padding:       0 var(--space-2xs);
        border-radius: var(--radius-sm);
        background:    var(--colour-state-hover);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-xs);
    }

    .re-end {
        flex:      1;
        min-width: 0;
        display:   flex;
    }

    .re-end :global(button) {
        max-width: 100%;
        min-width: 0;
    }

    .re-id {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-family:   var(--font-family-mono);
    }

</style>
