<!-- Restore Defaults (docs/library/sharing/defaults.md): every workflow, prompt, skill,
     agent, automation, dashboard, widget, task list, saved workspace and catalogue JIG ships, whether yours is
     unchanged, changed or deleted, or the default is new, and a way to bring each back. Restore
     Shipped Assets brings them all back; what you made yourself, your own tasks in a shipped
     list included, is never touched. Start Over's Delete Everything deletes everything made, and brings back only the
     defaults. -->
<script lang="ts">

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import PinInput from '#lib/components/PinInput.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { onDataChange } from '#lib/app/engine.svelte.ts';
    import { coalesced } from '#lib/utils/coalesced.ts';
    import { deleteEverything } from '#lib/app/sharing.svelte.ts';
    import { account } from '#lib/app/account/account.svelte.ts';
    import { listDefaults, restoreDefault, type DefaultState } from '#lib/app/defaults.ts';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefTab from './PrefTab.svelte';
    import PrefTable from './PrefTable.svelte';

    let defaults = $state<DefaultState[] | null>(null);
    let failed = $state(false);
    let confirm = $state<DefaultState | 'all' | null>(null);

    // Read once at a time, and once more after a burst of changes (a large import's).
    const load = coalesced(async () => {
        try {
            defaults = await listDefaults();
            failed = false;
        } catch {
            failed = true;
        }
    });

    onMount(() => {
        void load();
        return onDataChange((c) => {
            if (c.what === 'workflow' || c.what === 'catalogues' || c.what === 'agents' || c.what === 'automations' || c.what === 'dashboards' || c.what === 'layouts' || c.what === 'workspaces' || c.what === 'prompt' || c.what === 'tasks' || c.what === 'assets' || c.what === '*') void load();
        });
    });

    const LABEL: Record<DefaultState['status'], () => string> = {
        unchanged: () => t('Unchanged'),
        changed: () => t('Changed'),
        deleted: () => t('Deleted'),
        new: () => t('New')
    };

    const ACTION: Record<DefaultState['status'], () => string> = {
        unchanged: () => '',
        changed: () => t('Revert'),
        deleted: () => t('Restore'),
        new: () => t('Add')
    };

    const kinds = [
        { kind: 'workflow', get title() { return t('Workflows'); } },
        { kind: 'prompt', get title() { return t('Prompts'); } },
        { kind: 'skill', get title() { return t('Skills'); } },
        { kind: 'agent', get title() { return t('Agents'); } },
        { kind: 'automation', get title() { return t('Automations'); } },
        { kind: 'dashboard', get title() { return t('Dashboards'); } },
        { kind: 'layout', get title() { return t('Layouts'); } },
        { kind: 'task', get title() { return t('Task Lists'); } },
        { kind: 'workspace', get title() { return t('Workspaces'); } },
        { kind: 'catalogue', get title() { return t('Catalogues'); } }
    ] as const;

    /** A kind's table: its name heads the first column. */
    const columns = (title: string): TableColumn[] => [
        { key: 'name', label: title },
        { key: 'status', label: t('State'), width: '9rem' },
        { key: 'action', label: '', width: '6rem', align: 'right' }
    ];
    const row = (d: DefaultState) => ({ ...d }) as unknown as Record<string, unknown>;

    async function restore(list: DefaultState[]) {
        confirm = null;
        for (const d of list) if (!d.locked) await restoreDefault(d.id, d.name);
        await load();
    }

    const pending = $derived((defaults ?? []).filter((d) => d.status !== 'unchanged' && !d.locked));

    // ── Start over ───────────────────────────────────────────────────────────

    // The words typed to confirm, in the language shown; the engine is sent its own.
    const WORDS = $derived(t('delete everything'));
    let nuke = $state<{ typed: string; code: string; variables: boolean; files: boolean } | null>(null);
    // With sign-in on and an authenticator, its code confirms it, which the engine checks;
    // otherwise the words typed (docs/library/sharing/defaults.md#delete-everything).
    const by_code = $derived(account.confirm_with_code);
    const ready = $derived(!!nuke && (by_code ? nuke.code.length === 6 : nuke.typed.trim().toLocaleLowerCase(locale()) === WORDS.toLocaleLowerCase(locale())));

    /** A wrong code (said by a toast) opens the dialog again as it was, with the code empty. */
    async function startOver(): Promise<void> {
        const n = nuke;
        nuke = null;
        if (!n) return;
        const done = await deleteEverything(by_code ? { variables: n.variables, files: n.files, code: n.code } : n);
        if (!done && by_code) nuke = { ...n, code: '' };
    }

</script>

<PrefTab id="shipped">
<PrefSection id="defaults"
    title={t('Defaults')}
    description={tip('What JIG ships. Your copies are yours to change; when a newer version of JIG ships a newer default, unchanged copies follow it and changed ones are listed here. Duplicate a default before changing it to keep your version apart.')}
>
    {#snippet actions()}
        <Button size="sm" variant="outline" icon="lucide:rotate-ccw" disabled={!pending.length} tooltip={tip("Bring back every default as shipped. Your own workflows aren't touched.")} onclick={() => (confirm = 'all')}>{t('Restore Shipped Assets')}</Button>
    {/snippet}
    {#if failed}
        <div class="dp-muted">{t("Couldn't reach the engine.")}</div>
    {:else if !defaults}
        <div class="dp-muted">{t('Loading…')}</div>
    {:else if !defaults.length}
        <div class="dp-muted">{t('This JIG ships no defaults.')}</div>
    {:else}
        <div class="dp-tables">
            {#each kinds as k (k.kind)}
                {@const list = defaults.filter((d) => d.kind === k.kind)}
                {#if list.length}
                    <PrefTable columns={columns(k.title)} rows={list.map(row)} row_key="id">
                        {#snippet cell(col, r)}
                            {@const d = r as unknown as DefaultState}
                            {#if col.key === 'name'}
                                {d.name}
                            {:else if col.key === 'status'}
                                <span class="dp-status dp-status--{d.status}">{d.locked ? t('{state} · locked', { state: LABEL[d.status]() }) : LABEL[d.status]()}</span>
                            {:else if d.status !== 'unchanged'}
                                <Button size="xs" compact variant="ghost" disabled={d.locked} tooltip={d.locked ? tip('Unlock it first') : undefined} onclick={() => (d.status === 'changed' ? (confirm = d) : restore([d]))}>{ACTION[d.status]()}</Button>
                            {/if}
                        {/snippet}
                    </PrefTable>
                {/if}
            {/each}
        </div>
    {/if}
</PrefSection>
</PrefTab>

<PrefTab id="start-over">
<PrefSection id="start-over"
    title={t('Start Over')}
    description={tip("Delete everything you've made and keep only what JIG ships, as on a first start: workflows, agents, skills, prompts, dashboards, layouts, automations, tasks, chats, every database table, catalogues, saved workspaces, the window's layout and the Preferences kept with it. The log is kept.")}
>
    <div class="dp-start">
        <Button size="sm" variant="danger" icon="lucide:trash-2" onclick={() => (nuke = { typed: '', code: '', variables: false, files: false })}>{t('Delete Everything…')}</Button>
    </div>
</PrefSection>
</PrefTab>

{#if nuke}
    <ConfirmDialog
        open
        variant="danger"
        title={t('Delete everything?')}
        description={tip("Everything you've made goes, and only JIG's defaults come back. Every run stops, and the window loads again. This can't be undone.")}
        confirm_label={t('Delete Everything')}
        confirm_disabled={!ready}
        onconfirm={() => void startOver()}
        oncancel={() => (nuke = null)}
        onclose={() => (nuke = null)}
    >
        <div class="dp-nuke">
            <div class="dp-option">
                <Switch label={t('Reset environment variables')} checked={nuke.variables} onchange={(v) => nuke && (nuke.variables = v)} />
                <div class="dp-hint">{t("Back to the system's, as JIG found them.")}</div>
            </div>
            <div class="dp-option">
                <Switch label={t('Empty the files folder')} checked={nuke.files} onchange={(v) => nuke && (nuke.files = v)} />
                <div class="dp-hint">{t('Your files there go too.')}</div>
            </div>
            {#if by_code}
                <div class="dp-type">{t('To confirm, enter the code from your authenticator app.')}</div>
                <div class="dp-code">
                    <PinInput aria_label={t('Code from the authenticator')} bind:value={nuke.code} />
                </div>
            {:else}
                <div class="dp-type">{#each t.parts('To confirm, type {words} below.', { words: WORDS }) as part, i (i)}{#if typeof part === 'string'}{part}{:else}<strong>{part.value}</strong>{/if}{/each}</div>
                <TextField
                    large
                    aria_label={t('Type “{words}” to confirm', { words: WORDS })}
                    placeholder={WORDS}
                    autocomplete="off"
                    success={ready}
                    value={nuke.typed}
                    oninput={(e) => nuke && (nuke.typed = (e.currentTarget as HTMLInputElement).value)}
                />
            {/if}
        </div>
    </ConfirmDialog>
{/if}

{#if confirm}
    <ConfirmDialog
        open
        variant="danger"
        title={confirm === 'all' ? t('Restore shipped assets?') : t('Revert “{name}” to the default?', { name: confirm.name })}
        description={confirm === 'all'
            ? tip('Every changed default goes back to how JIG ships it, and deleted ones come back. Your changes to them are lost; what you made yourself, your own tasks included, is untouched.')
            : tip('Your changes to it are lost. To keep them, duplicate it first.')}
        confirm_label={confirm === 'all' ? t('Restore Shipped Assets') : t('Revert')}
        onconfirm={() => restore(confirm === 'all' ? pending : confirm ? [confirm] : [])}
        oncancel={() => (confirm = null)}
        onclose={() => (confirm = null)}
    />
{/if}

<style>

    .dp-status { color: var(--colour-text-secondary); }
    .dp-status--changed { color: var(--colour-feedback-warning); }
    .dp-status--deleted,
    .dp-status--new { color: var(--colour-feedback-info); }


    .dp-tables {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .dp-muted { color: var(--colour-text-secondary); }

    .dp-start { display: flex; }

    /* The options, then what to type above the field it's typed in. */
    .dp-nuke {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-sm);
        text-align:     start;
    }

    .dp-option {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    /* Under the switch's label, past the switch. */
    .dp-hint {
        padding-inline-start: 2.875rem;
        font-size:    var(--font-size-xs);
        color:        var(--colour-text-tertiary);
    }

    .dp-type {
        margin-top: var(--space-xs);
        text-align: center;
        color:      var(--colour-text-secondary);
    }

    .dp-type strong { color: var(--colour-text-primary); }

    .dp-code {
        display:         flex;
        justify-content: center;
    }

</style>
