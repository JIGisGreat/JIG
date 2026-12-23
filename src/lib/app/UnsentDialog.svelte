<!-- Asks before an account's calendar, address book or task list is removed with changes its server hasn't
     taken (`unsent.svelte.ts`). Mounted once in the window. -->
<script lang="ts">

    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { unsent } from './unsent.svelte.ts';

    // Bound, so the dialog closing itself and the next request both reach it.
    let open = $state(false);
    $effect(() => {
        if (unsent.answer) open = true;
    });

</script>

<ConfirmDialog
    bind:open
    title={t(['Remove “{name}” and lose a change?', 'Remove “{name}” and lose {n} changes?'], { name: unsent.name, n: unsent.count })}
    description={`${unsent.why} ${t('Undo brings it back from its server, without them. Cancel keeps it, and they’re sent once the server takes them.')}`}
    variant="danger"
    confirm_label={t('Remove and Lose Them')}
    onconfirm={() => unsent.answer?.(true)}
    oncancel={() => unsent.answer?.(false)}
    onclose={() => unsent.answer?.(false)}
/>
