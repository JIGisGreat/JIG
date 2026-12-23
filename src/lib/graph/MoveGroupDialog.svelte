<!-- Move to New Workflow (docs/graph/groups.md#move-to-new-workflow): the new workflow's name and
     its asset metadata, starting from the group's. Mounted once in the window; a group instance's
     right-click calls `askMoveGroup()`. -->
<script lang="ts">

    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import AssetFields from '#lib/editors/assets/AssetFields.svelte';
    import type { AssetMeta } from './types.ts';
    import { LINK_PREFIX } from './editor/view.svelte.ts';
    import { moveGroup, moving } from './workflow/move-group.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    // Bound, so the dialog closing itself and the next request both reach it.
    let open = $state(false);
    let name = $state('');
    let meta = $state<AssetMeta>({});
    $effect(() => {
        if (moving.wf === null) return;
        name = moving.name;
        meta = moving.asset;
        open = true;
    });

    function close() {
        moving.wf = null;
    }

    function move() {
        const { wf, group } = moving;
        close();
        if (wf) void moveGroup(wf, group, name.trim(), $state.snapshot(meta));
    }

    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter' && name.trim()) move();
    };

</script>

<ConfirmDialog
    bind:open
    title={t('Move to New Workflow')}
    description={t('The group becomes a saved workflow of its own, marked as an asset, and every instance of it here links it.')}
    confirm_label={t('Move')}
    confirm_disabled={!name.trim()}
    onconfirm={move}
    oncancel={close}
    onclose={close}
>
    <div class="mg win-chrome">
        <TextField compact caret label={t('Name')} bind:value={name} onkeydown={stop} />
        <AssetFields {meta} describe={moving.wf ? { key: `${LINK_PREFIX}${moving.wf.id}:${moving.group}`, name, draft: () => moving.wf?.toDocument() } : undefined} onchange={(change) => (meta = { ...meta, ...change })} />
    </div>
</ConfirmDialog>

<style>

    .mg {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

</style>
