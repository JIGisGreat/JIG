<!-- The Contact editor's Notes (docs/editors/contact.md#layout): rendered as Markdown; Edit (or a
     double-click) turns them into a text field, and clicking away or Ctrl+Enter saves them as one
     undo step, Esc putting them back, as the Event editor's description is edited. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import { tick } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import DictateButton from '#lib/app/DictateButton.svelte';

    interface Props {
        notes:    string;
        locked:   boolean;
        open:     boolean;
        ontoggle: (open: boolean) => void;
        onsave:   (notes: string) => void;
    }

    let { notes, locked, open, ontoggle, onsave }: Props = $props();

    let editing = $state(false);
    let draft = $state('');
    let box: HTMLDivElement | undefined = $state();
    let cancelled = false;

    /** Edit the notes: the section opens and the field takes the keys. */
    export async function edit() {
        if (locked) return;
        if (!editing) draft = notes;
        editing = true;
        if (!open) ontoggle(true);
        await tick();
        box?.querySelector('textarea')?.focus();
    }

    function finish() {
        editing = false;
        if (!cancelled && draft !== notes) onsave(draft);
        cancelled = false;
    }

    function keys(e: KeyboardEvent) {
        e.stopPropagation();
        const field = e.currentTarget as HTMLTextAreaElement;
        if (e.key === 'Escape') {
            cancelled = true;
            field.blur();
        } else if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) field.blur();
    }

</script>

<CollapsibleSection title={t('Notes')} {open} {ontoggle}>
    {#snippet actions()}
        {#if editing}
            <DictateButton field={() => box?.querySelector('textarea')} />
        {:else if !locked}
            <Button size="xs" compact variant="ghost" icon="lucide:pencil" onclick={() => void edit()}>{t('Edit')}</Button>
        {/if}
    {/snippet}
    {#if editing}
        <div class="cn-edit" bind:this={box}>
            <TextArea aria_label={t('Notes')} placeholder={t('Markdown: **bold**, lists, links')} bind:value={draft} height="10rem" max_height="40rem" onblur={finish} onkeydown={keys} />
            <div class="cn-hint">{t('Saved when you click away, or Ctrl+Enter; Esc puts it back.')}</div>
        </div>
    {:else if notes.trim()}
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div class="cn-text" translate="no" ondblclick={() => void edit()}><Markdown source={notes} /></div>
    {:else if !locked}
        <button type="button" class="cn-empty" onclick={() => void edit()}>{t('No notes. Click to write some, in Markdown.')}</button>
    {:else}
        <div class="cn-hint">{t('No notes.')}</div>
    {/if}
</CollapsibleSection>

<style>

    .cn-text { color: var(--colour-text-primary); }

    .cn-edit {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .cn-empty {
        all:           unset;
        padding:       var(--space-xs);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-tertiary);
        cursor:        text;
    }

    .cn-empty:hover { background: var(--colour-state-hover); }
    .cn-empty:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .cn-hint { color: var(--colour-text-tertiary); }

</style>
