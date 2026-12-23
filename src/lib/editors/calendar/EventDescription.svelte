<!-- The Event editor's Description (docs/editors/event.md#layout): shown formatted, as Markdown, or
     for the HTML Outlook and Google send, the engine's sandboxed page in a frame, as the Mail
     editor shows a message (nothing in it runs, and pictures from the web load when asked). Edit
     (or a double-click) turns it into a text field, HTML as it came; clicking away or Ctrl+Enter
     saves it as one undo step, and Esc puts it back. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { tick } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import PageFrame from '#lib/editors/mail/PageFrame.svelte';
    import { descriptionPage, isHtml, type CalendarEvent } from './calendar.svelte.ts';

    interface Props {
        ev:       CalendarEvent;
        locked:   boolean;
        open:     boolean;
        ontoggle: (open: boolean) => void;
        onsave:   (description: string) => void;
    }

    let { ev, locked, open, ontoggle, onsave }: Props = $props();

    let editing = $state(false);
    let draft = $state('');
    let box: HTMLDivElement | undefined = $state();
    let cancelled = false;
    /** Pictures from the web, asked for while this event is shown. */
    let pictures = $state<string | null>(null);

    const html = $derived(isHtml(ev.description));
    const web = $derived(html && /\b(?:src|background)\s*=\s*["']?\s*(?:https?:)?\/\//i.test(ev.description));

    /** Edit the description: the section opens and the field takes the keys. */
    export async function edit() {
        if (locked) return;
        if (!editing) draft = ev.description;
        editing = true;
        if (!open) ontoggle(true);
        await tick();
        box?.querySelector('textarea')?.focus();
    }

    function finish() {
        editing = false;
        if (!cancelled && draft !== ev.description) onsave(draft);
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

<CollapsibleSection title={t('Description')} {open} {ontoggle}>
    {#snippet actions()}
        {#if web && !editing && pictures !== ev.id}
            <Button size="xs" compact variant="ghost" icon="lucide:image" tooltip={tip('Load its pictures from the web, which tells their sender it was read')}
                onclick={() => (pictures = ev.id)}>{t('Load Pictures')}</Button>
        {/if}
        {#if !editing && !locked}
            <Button size="xs" compact variant="ghost" icon="lucide:pencil" onclick={() => void edit()}>{t('Edit')}</Button>
        {/if}
    {/snippet}
    {#if editing}
        <div class="ed-edit" bind:this={box}>
            <TextArea aria_label={t('Description')} placeholder={t('Markdown: **bold**, lists, links')} bind:value={draft} height="10rem" max_height="40rem" onblur={finish} onkeydown={keys} />
            <div class="ed-hint">{html ? t('Its HTML, as it came. Saved when you click away, or Ctrl+Enter; Esc puts it back.') : t('Saved when you click away, or Ctrl+Enter; Esc puts it back.')}</div>
        </div>
    {:else if html}
        <!-- Nothing in it runs or reaches the page: the engine's policy and the frame's sandbox
             both say so. Made again when it changes, edited or synced, since its address doesn't. -->
        {#key ev.description}
        <PageFrame class="ed-frame" title={t('The description')} url={descriptionPage(ev.id, pictures === ev.id)} />
        {/key}
    {:else if ev.description.trim()}
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div class="ed-text" translate="no" ondblclick={() => void edit()}><Markdown source={ev.description} /></div>
    {:else if !locked}
        <button type="button" class="ed-empty" onclick={() => void edit()}>{t('No description. Click to write one, in Markdown.')}</button>
    {:else}
        <div class="ed-hint">{t('No description.')}</div>
    {/if}
</CollapsibleSection>

<style>

    .ed-text { color: var(--colour-text-primary); }

    .ed-edit {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    /* Described for a white page, as mail is (`mail/page.py`); dragged taller at its corner. */
    :global(.ed-frame) {
        width:         100%;
        height:        16rem;
        min-height:    6rem;
        border:        1px solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        background:    #fff;
        resize:        vertical;
    }

    .ed-empty {
        all:           unset;
        padding:       var(--space-xs);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-tertiary);
        cursor:        text;
    }

    .ed-empty:hover { background: var(--colour-state-hover); }
    .ed-empty:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .ed-hint { color: var(--colour-text-tertiary); }

</style>
