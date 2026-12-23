<!-- The window's question before something is done (`asking.svelte.ts`): go on or not, or a
     name for what's made. Mounted once in the window. -->
<script lang="ts">

    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import Button from '#lib/components/Button.svelte';
    import { asking, OTHER } from './asking.svelte.ts';

    let typed = $state('');
    // Bound, so the dialog closing itself and the next question both reach it.
    let open = $state(false);
    $effect(() => {
        const q = asking.question;
        open = !!q;
        if (q?.field) typed = q.field.value;
    });

    const answer = (text: string | null) => asking.answer?.(text);

</script>

{#if asking.question}
    {@const q = asking.question}
    <ConfirmDialog
        bind:open
        title={q.title}
        description={q.description}
        variant={q.danger ? 'danger' : 'default'}
        confirm_label={q.label}
        confirm_disabled={!!q.field && !typed.trim()}
        onconfirm={() => answer(q.field ? typed : '')}
        oncancel={() => answer(null)}
        onclose={() => answer(null)}
    >
        {#if q.other}
            <Button variant="outline" onclick={() => answer(OTHER)}>{q.other}</Button>
        {/if}
        {#if q.field}
            <div>
                <!-- The name takes the caret, its text selected to type over (holdFocus). -->
                <TextField caret label={q.field.label} bind:value={typed}
                    onkeydown={(e) => { if (e.key === 'Enter' && typed.trim()) { e.preventDefault(); answer(typed); } }} />
            </div>
        {/if}
    </ConfirmDialog>
{/if}
