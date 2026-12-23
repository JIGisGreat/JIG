<!-- The Mail editor's list (docs/editors/mail.md#layout): a row each, newest first: the sender (the
     recipients in Drafts and Sent), named as their contact is, and the date, then the subject with
     a clip for attachments and the flag; unread in bold, Not Synced marked. Only the rows in view
     are drawn, and the next page is asked for as it scrolls near the end. Selected as every
     list's are; dragged onto a folder, what's selected goes with it. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import { timeOfDay } from '#lib/app/when.ts';
    import { listOf } from '#lib/utils/list.ts';
    import Icon from '#lib/components/Icon.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import { dragLabel } from '#lib/utils/drag_image.ts';
    import { MAIL_DRAG_TYPE, type MailMessage } from './mail.svelte.ts';
    import { isDraft, messageContext } from './mail-menus.ts';
    import type { MailView } from './mail-view.svelte.ts';

    interface Props {
        mv: MailView;
    }

    let { mv }: Props = $props();

    let list: VirtualList<MailMessage> | undefined = $state();
    let box: HTMLDivElement | undefined = $state();

    // The one open is brought into view when it changes (J, K, a delete).
    $effect(() => {
        const id = mv.space.selected;
        void mv.rows;
        if (id) untrack(() => list?.reveal(mv.order.indexOf(id)));
    });

    // Near the end, the next page; again after it comes, in case it didn't fill the view.
    function scrolled() {
        if (box && box.scrollTop + box.clientHeight > box.scrollHeight - 1200) void mv.loadMore();
    }
    $effect(() => {
        void mv.rows;
        untrack(scrolled);
    });

    /** Today's time, else the day, with the year when it isn't this one. */
    function dated(iso: string | null): string {
        if (!iso) return '';
        const d = new Date(iso);
        const now = new Date();
        if (d.toDateString() === now.toDateString()) return timeOfDay(d);
        return d.toLocaleDateString(locale(), d.getFullYear() === now.getFullYear() ? { day: 'numeric', month: 'short' } : { dateStyle: 'short' });
    }

    const who = (m: MailMessage) => (mv.outgoing ? listOf(m.to.map((a) => mv.nameOf(a))) || t('(No recipients)') : mv.nameOf(m.from) || t('(No sender)'));

    function dragstart(e: DragEvent, m: MailMessage) {
        const ids = mv.pk.marked.has(m.id) ? mv.pk.chosen : [m.id];
        e.dataTransfer?.setData(MAIL_DRAG_TYPE, ids.join('\n'));
        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
        dragLabel(e, ids.length > 1 ? t(['{n} message', '{n} messages'], { n: ids.length }) : m.subject || t('(No subject)'));
    }

</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<div class="mr" role="listbox" tabindex="-1" aria-label={t('Messages')} aria-multiselectable="true" bind:this={box} onscroll={scrolled}
    onclick={(e) => { if (e.target === e.currentTarget) mv.pk.selectAll(false); }}>
    {#if mv.loaded && !mv.rows.length}
        <div class="mr-empty">{mv.space.query.trim() || mv.space.from || mv.space.to || mv.space.subject ? t('No messages match.') : t('No messages here.')}</div>
    {/if}
    <VirtualList bind:this={list} items={mv.rows} key={(m) => m.id} estimate={48}>
        {#snippet children(m)}
            <!-- svelte-ignore a11y_click_events_have_key_events -->
            <div class="mr-row" class:is-selected={mv.pk.marked.has(m.id)} class:is-unread={!m.read} role="option" aria-selected={mv.pk.marked.has(m.id)} tabindex="-1"
                data-message={m.id} draggable="true"
                onclick={(e) => mv.pk.click(e, m.id)}
                ondblclick={() => (isDraft(m) ? void mv.editDraft(m.id) : (mv.space.sidebar = true))}
                oncontextmenu={(e) => messageContext(mv, m, e)}
                ondragstart={(e) => dragstart(e, m)}>
                <div class="mr-who" translate="no">{who(m)}</div>
                <div class="mr-date">{dated(m.date)}</div>
                <div class="mr-subject" translate="no">{m.subject || t('(No subject)')}</div>
                <div class="mr-marks">
                    {#if !m.synced}<span role="img" aria-label={t('Not Synced')} data-tooltip={t('Changed here and not yet sent to its server')}><Icon icon="lucide:cloud-off" size="0.8rem" colour="currentColor" /></span>{/if}
                    {#if m.attachments.length}<span role="img" aria-label={t('Attachments')}><Icon icon="lucide:paperclip" size="0.8rem" colour="currentColor" /></span>{/if}
                    {#if m.flagged}<span role="img" aria-label={t('Flagged')}><Icon icon="lucide:flag" size="0.8rem" colour="var(--colour-feedback-error)" /></span>{/if}
                </div>
            </div>
        {/snippet}
    </VirtualList>
</div>

<style>

    .mr {
        flex:       1;
        min-height: 0;
        overflow-y: auto;
        padding:    var(--space-xs);
    }

    .mr-row {
        display:               grid;
        grid-template-columns: minmax(0, 1fr) auto;
        column-gap:            var(--space-sm);
        row-gap:               1px;
        padding:               var(--space-2xs) var(--space-sm);
        border-radius:         var(--radius-sm);
        color:                 var(--colour-text-secondary);
        cursor:                default;
        outline:               none;
    }

    .mr-row:hover { background: var(--colour-state-hover); }

    .mr-row.is-selected {
        background: var(--colour-state-highlight);
        color:      var(--colour-text-primary);
    }

    .mr-who, .mr-subject {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .mr-who { color: var(--colour-text-primary); }
    .mr-subject { font-size: var(--font-size-sm); }
    .mr-row.is-unread .mr-who, .mr-row.is-unread .mr-subject { font-weight: var(--font-weight-semibold); color: var(--colour-text-primary); }

    .mr-date {
        color:                var(--colour-text-tertiary);
        font-size:            var(--font-size-xs);
        font-variant-numeric: tabular-nums;
        justify-self:         end;
    }

    .mr-marks {
        display:      flex;
        gap:          var(--space-2xs);
        color:        var(--colour-text-tertiary);
        justify-self: end;
    }

    .mr-empty {
        padding:    var(--space-xl);
        color:      var(--colour-text-tertiary);
        text-align: center;
    }

</style>
