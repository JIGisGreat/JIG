<!-- The window's dialogs that wait for a question, mounted once: a workflow's unlocking, moving a
     group and deleting a workflow, an account's things deleted unsent (`unsent.svelte.ts`) and the
     window's questions (`asking.svelte.ts`). -->
<script lang="ts">

    import DeleteWorkflowDialog from '#lib/graph/DeleteWorkflowDialog.svelte';
    import MoveGroupDialog from '#lib/graph/MoveGroupDialog.svelte';
    import UnlockDialog from '#lib/graph/UnlockDialog.svelte';
    import AskingDialog from './AskingDialog.svelte';
    import UnsentDialog from './UnsentDialog.svelte';

</script>

<UnlockDialog />
<MoveGroupDialog />
<DeleteWorkflowDialog />
<UnsentDialog />
<AskingDialog />
