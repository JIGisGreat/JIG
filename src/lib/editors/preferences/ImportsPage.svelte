<!-- Preferences › Imports (docs/library/sharing/importing.md#the-imports-list): every import but a
     backup, newest first, its things with their states against how they arrived, and Reset, Remove
     and Forget, asking first when changes would be lost. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import { onDataChange } from '#lib/app/engine.svelte.ts';
    import { kindOf } from '#lib/app/kinds.ts';
    import { exact, when } from '#lib/app/when.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import { listOf } from '#lib/utils/list.ts';
    import { forgetImport, getImport, listImports, removeImport, resetImport, type ImportRecord, type ImportedThing } from './imports.ts';
    import PrefSection from './PrefSection.svelte';
    import PrefTable from './PrefTable.svelte';

    let imports = $state<ImportRecord[] | null>(null);
    let failed = $state(false);
    let timer: ReturnType<typeof setTimeout> | undefined;

    async function load() {
        try {
            imports = await listImports();
            failed = false;
        } catch {
            failed = true;
        }
    }

    // Any change can change a thing's state, so the list is asked for again once changes settle.
    onMount(() => {
        void load();
        const stop = onDataChange(() => {
            clearTimeout(timer);
            timer = setTimeout(load, 300);
        });
        return () => { stop(); clearTimeout(timer); };
    });

    const STATE: Record<ImportedThing['state'], () => string> = {
        unchanged: () => t('As imported'),
        changed: () => t('Changed'),
        removed: () => t('Removed')
    };

    const columns: TableColumn[] = $derived([
        { key: 'name', label: t('Name') },
        { key: 'kind', label: t('Kind'), width: '8rem' },
        { key: 'state', label: t('State'), width: '9rem' },
        { key: 'action', label: '', width: '5rem', align: 'right' }
    ]);
    const row = (t: ImportedThing) => ({ ...t }) as unknown as Record<string, unknown>;
    const seconds = (iso: string) => Date.parse(iso) / 1000;
    const quoted = (list: { name: string }[]) => listOf(list.map((x) => t('“{name}”', { name: x.name })));

    // ── Asking first ─────────────────────────────────────────────────────────

    type Ask =
        | { what: 'reset'; rec: ImportRecord; things: ImportedThing[] }
        | { what: 'remove'; rec: ImportRecord; detail: ImportRecord | null }
        | { what: 'forget'; rec: ImportRecord };
    let ask = $state<Ask | null>(null);

    /** Reset loses changes only for things changed since: otherwise it's done at once. */
    function reset(rec: ImportRecord, things: ImportedThing[]) {
        const all = things.length === rec.things.length;
        if (things.some((t) => t.state === 'changed' && !t.locked)) ask = { what: 'reset', rec, things };
        else void resetImport(rec, all ? [] : things.map((t) => t.ref));
    }

    /** Remove always asks, naming what's changed and what here uses what it deletes. */
    async function remove(rec: ImportRecord) {
        ask = { what: 'remove', rec, detail: null };
        try {
            const detail = await getImport(rec.id);
            if (ask?.what === 'remove' && ask.rec.id === rec.id) ask = { ...ask, detail };
        } catch {
            // Asked without the details.
        }
    }

    function confirm() {
        const a = ask;
        ask = null;
        if (!a) return;
        if (a.what === 'reset') void resetImport(a.rec, a.things.length === a.rec.things.length ? [] : a.things.map((t) => t.ref));
        else if (a.what === 'remove') void removeImport(a.rec);
        else void forgetImport(a.rec);
    }

    const removing = $derived(ask?.what === 'remove' ? ask : null);
    const deleted = $derived(removing?.detail?.things.filter((t) => !t.replaced && t.state !== 'removed') ?? []);
    const changed = $derived((removing?.detail ?? removing?.rec)?.things.filter((t) => t.state === 'changed') ?? []);
    const users = $derived(deleted.flatMap((t) => (t.used_by ?? []).map((u) => ({ ...u, of: t.name }))));

    const TITLE = { reset: () => t('Reset'), remove: () => t('Remove'), forget: () => t('Forget') } as const;

</script>

<PrefSection id="imports"
    title={t('Imports')}
    description={tip("What each import added or replaced, and whether it's changed since. Reset brings things back as they arrived, Remove undoes the import, and Forget keeps the things and drops the record. Backups aren't listed.")}
>
    {#if failed}
        <div class="ip-muted">{t("Couldn't reach the engine.")}</div>
    {:else if !imports}
        <div class="ip-muted">{t('Loading…')}</div>
    {:else if !imports.length}
        <div class="ip-muted">{t('Nothing imported yet. Imports from File › Import… and dropped files are listed here.')}</div>
    {:else}
        <div class="ip-list">
            {#each imports as rec (rec.id)}
                {@const resettable = rec.things.filter((t) => t.state !== 'unchanged' && !t.locked)}
                <div class="ip-import" role="group" aria-label={rec.name}>
                    <div class="ip-head">
                        <div class="ip-title">
                            <div class="ip-name">{rec.name}</div>
                            <div class="ip-meta">
                                <span data-tooltip={exact(seconds(rec.when))}>{when(seconds(rec.when))}</span>
                                {#if rec.kind === 'share'}{t('· shared package')}{/if}
                                · {bytes(rec.size)}
                                {#if rec.keep_automations && rec.keep_approvals}
                                    {t('· kept automations on and approvals')}
                                {:else if rec.keep_automations}
                                    {t('· kept automations on')}
                                {:else if rec.keep_approvals}
                                    {t('· kept approvals')}
                                {/if}
                            </div>
                        </div>
                        <div class="ip-actions">
                            <Button size="sm" variant="outline" icon="lucide:rotate-ccw" disabled={!resettable.length} tooltip={tip('Bring back everything as it arrived')} onclick={() => reset(rec, rec.things)}>{t('Reset All')}</Button>
                            <Button size="sm" variant="outline" icon="lucide:undo-2" tooltip={tip('Delete what it added and put back what it replaced')} onclick={() => remove(rec)}>{t('Remove…')}</Button>
                            <Button size="sm" variant="ghost" icon="lucide:archive-x" tooltip={tip('Keep its things and drop the record')} onclick={() => (ask = { what: 'forget', rec })}>{t('Forget…')}</Button>
                        </div>
                    </div>
                    <PrefTable {columns} rows={rec.things.map(row)} row_key="ref">
                        {#snippet cell(col, r)}
                            {@const thing = r as unknown as ImportedThing}
                            {#if col.key === 'name'}
                                {thing.name}
                            {:else if col.key === 'kind'}
                                <span class="ip-dim">{thing.replaced ? t('{kind}, replaced', { kind: kindOf(thing.kind).label }) : kindOf(thing.kind).label}</span>
                            {:else if col.key === 'state'}
                                <span class="ip-state ip-state--{thing.state}">{thing.locked ? t('{state} · locked', { state: STATE[thing.state]() }) : STATE[thing.state]()}</span>
                            {:else if thing.state !== 'unchanged'}
                                <Button size="xs" compact variant="ghost" disabled={thing.locked} tooltip={thing.locked ? tip('Unlock it first') : tip('Bring it back as it arrived')} onclick={() => reset(rec, [thing])}>{t('Reset')}</Button>
                            {/if}
                        {/snippet}
                    </PrefTable>
                </div>
            {/each}
        </div>
    {/if}
</PrefSection>

{#if ask}
    {@const a = ask}
    <ConfirmDialog
        open
        variant={a.what === 'forget' ? 'default' : 'danger'}
        title={a.what === 'reset' ? t('Reset “{name}”?', { name: a.things.length === 1 ? a.things[0].name : a.rec.name })
            : a.what === 'remove' ? t('Remove the import “{name}”?', { name: a.rec.name })
            : t('Forget the import “{name}”?', { name: a.rec.name })}
        description={a.what === 'reset' ? tip('Changed since it arrived, so your changes are lost.')
            : a.what === 'remove' ? tip("What it added is deleted, changes since too, and what it replaced is put back as it was. A locked workflow is kept. This can't be undone.")
            : tip("Its things stay as they are, as your own. It can't be reset or removed afterwards.")}
        confirm_label={TITLE[a.what]()}
        onconfirm={confirm}
        oncancel={() => (ask = null)}
        onclose={() => (ask = null)}
    >
        <div class="ip-ask">
            {#if a.what === 'reset'}
                <div>{t('Changed: {names}.', { names: quoted(a.things.filter((x) => x.state === 'changed')) })}</div>
            {:else if a.what === 'remove'}
                {#if !a.detail}
                    <div class="ip-muted">{t('Finding what uses it…')}</div>
                {/if}
                {#if changed.length}
                    <div>{t('Changed since it arrived: {names}.', { names: quoted(changed) })}</div>
                {/if}
                {#each users as u (`${u.kind}/${u.id}/${u.of}`)}
                    <div>{t('“{name}” ({kind}) uses “{used}”, and will find it missing.', { name: u.name, kind: kindOf(u.kind).name, used: u.of })}</div>
                {/each}
            {/if}
        </div>
    </ConfirmDialog>
{/if}

<style>

    .ip-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-lg);
    }

    .ip-import {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .ip-head {
        display:     flex;
        flex-wrap:   wrap;
        align-items: flex-end;
        gap:         var(--space-xs) var(--space-md);
        max-width:   52rem;
    }

    .ip-title {
        flex:      1;
        min-width: 12rem;
    }

    .ip-name {
        font-weight:   var(--font-weight-semibold);
        overflow-wrap: anywhere;
    }

    .ip-meta,
    .ip-dim,
    .ip-muted { color: var(--colour-text-secondary); }

    .ip-actions {
        display: flex;
        gap:     var(--space-xs);
    }

    .ip-state { color: var(--colour-text-secondary); }
    .ip-state--changed { color: var(--colour-feedback-warning); }
    .ip-state--removed { color: var(--colour-feedback-info); }

    .ip-ask {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-sm);
        text-align:     start;
    }

</style>
