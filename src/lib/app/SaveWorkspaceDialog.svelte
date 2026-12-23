<!-- Save Workspace… (docs/editors/window/workspaces.md#saved-workspaces): the name a copy of a
     tab's workspace is saved under, its own to start with. Opened from the tab's right-click or a
     canvas's header menu, through `savingWorkspace`; given a saved workspace (`renaming`), it's
     the Rename dialog that +'s right-click opens. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { layout, savedWorkspaces, workspaceName } from './layout.svelte.ts';
    import { renameSaved, saveWorkspace } from './saved-workspaces.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The tab being saved. */
        id?:       string | null;
        /** The saved workspace being renamed, by key. */
        renaming?: string | null;
        onclose:   () => void;
    }

    let { id, renaming, onclose }: Props = $props();

    const saved = savedWorkspaces().find((w) => !!renaming && w.key === renaming);
    const ws = layout.workspaces.find((w) => !!id && w.id === id);
    let name = $state(saved?.name ?? (ws ? workspaceName(ws) : ''));
    let busy = $state(false);

    async function save() {
        if (!name.trim() || busy) return;
        busy = true;
        if (saved) await renameSaved(saved, name);
        else if (id) await saveWorkspace(id, name);
        busy = false;
        onclose();
    }

</script>

<Modal open title={saved ? t('Rename Saved Workspace') : t('Save Workspace')} size="sm" {onclose}>
    <div class="swd">
        <TextField caret label={t('Name')} bind:value={name} helper={saved ? tip('Tabs added from it keep their own names') : tip('Offered by + and listed in the Resource Manager, its editors without what they show scrolled or selected')}
            onkeydown={(e) => { if (e.key === 'Enter') void save(); }} />
    </div>
    {#snippet footer()}
        <Button variant="ghost" onclick={onclose}>{t('Cancel')}</Button>
        {#if saved}
            <Button variant="solid" icon="lucide:pencil" disabled={!name.trim() || busy} onclick={() => void save()}>{t('Rename')}</Button>
        {:else}
            <Button variant="solid" icon="lucide:save" disabled={!name.trim() || busy} onclick={() => void save()}>{t('Save')}</Button>
        {/if}
    {/snippet}
</Modal>

<style>

    .swd { display: flex; flex-direction: column; gap: var(--space-md); }

</style>
