<!-- Asks before deleting a workflow (docs/editors/resource-manager.md#deleting), listing what
     uses it: what links it shows the link as missing until it's back, as Blender leaves a deleted
     library's links. Mounted once in the window; anything that offers Delete calls
     `askDeleteWorkflow()`. -->
<script lang="ts">

    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import { assetKey } from '#lib/editors/assets/library.svelte.ts';
    import { followUsers, usage, type ResourceUser } from '#lib/editors/assets/resources.svelte.ts';
    import { kindOf } from '#lib/app/kinds.ts';
    import { deleteWorkflow } from './show-workflow.ts';
    import { deleting, findOpen } from './workflow.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    // Bound, so the dialog closing itself and the next request both reach it.
    let open = $state(false);
    $effect(() => {
        if (deleting.id !== null) open = true;
    });

    // Users are read while it asks.
    $effect(() => {
        if (open) return followUsers();
    });

    /** What uses any of its groups, besides itself, once each. */
    const users = $derived.by(() => {
        const id = deleting.id;
        if (!id) return [];
        const prefix = assetKey(id, '');
        const seen = new Map<string, ResourceUser>();
        for (const [key, list] of Object.entries(usage.users)) {
            if (!key.startsWith(prefix)) continue;
            for (const u of list) if (!u.key.startsWith(prefix)) seen.set(`${u.kind}:${u.key}`, u);
        }
        return [...seen.values()].sort((a, b) => a.name.localeCompare(b.name));
    });

    const wf = $derived(findOpen(deleting.id));

    const description = $derived(
        wf && !wf.persisted
            ? t('It was never saved, so it’s only closed, and its changes are lost.')
            : wf?.dirty ? t('Its unsaved changes go with it. Undo brings it back.') : t('Undo brings it back.')
    );

    function close() {
        deleting.id = null;
    }

</script>

<ConfirmDialog
    bind:open
    title={t('Delete the workflow “{name}”?', { name: deleting.name })}
    {description}
    variant="danger"
    confirm_label={t('Delete')}
    onconfirm={() => { const id = deleting.id; close(); if (id) void deleteWorkflow(id); }}
    oncancel={close}
    onclose={close}
>
    {#if !wf || wf.persisted}
        <div class="dw">
            {#if !usage.read}
                <div class="dw-muted">{t('Looking for what uses it…')}</div>
            {:else if users.length}
                <div class="dw-head">{t(['Used by one, which will show it as missing:', 'Used by {n}, which will show it as missing:'], { n: users.length })}</div>
                {#each users as u (u.kind + u.key)}
                    <div class="dw-user">
                        <div class="dw-name">{u.name}</div>
                        <div class="dw-muted">{kindOf(u.kind).label}</div>
                    </div>
                {/each}
            {:else}
                <div class="dw-muted">{t('Nothing saved uses it.')}</div>
            {/if}
        </div>
    {/if}
</ConfirmDialog>

<style>

    .dw {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        max-height:     12rem;
        overflow-y:     auto;
        /* The dialog is portaled, out of the window's fonts. */
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-sm);
    }

    .dw-head  { color: var(--colour-text-secondary); }
    .dw-muted { color: var(--colour-text-tertiary); }

    .dw-user {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .dw-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

</style>
