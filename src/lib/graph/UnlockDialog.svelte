<!-- Asks before unlocking a workflow (docs/graph/model.md#locked-workflows). Mounted once in the
     window; anything that offers Unlock calls `askUnlock()`. Only the user can unlock: there's
     no node for it, and the engine takes it only from here. -->
<script lang="ts">

    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import { unlocking, unlockWorkflow } from './workflow.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    // Bound, so the dialog closing itself and the next request both reach it.
    let open = $state(false);
    $effect(() => {
        if (unlocking.id !== null) open = true;
    });

    function close() {
        unlocking.id = null;
    }

</script>

<ConfirmDialog
    bind:open
    title={t('Unlock “{name}”?', { name: unlocking.name })}
    description={t("Once it's unlocked, you, and workflows and agents that change workflows, can change or delete it. You can lock it again at any time.")}
    confirm_label={t('Unlock')}
    onconfirm={() => { const { id, name } = unlocking; close(); if (id) void unlockWorkflow(id, name); }}
    oncancel={close}
    onclose={close}
/>
