<!-- The Mail editor's sidebar (N, docs/editors/mail.md#layout): what's known of the message open:
     From, To, Cc and Reply-To, each with its contact (Open) or Add to Contacts; the date, the
     account and folder, size and flags; its attachments with Save; the thread's other messages in
     the index; and Headers, every header as it came. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import { listOf } from '#lib/utils/list.ts';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import { exact } from '#lib/app/when.ts';
    import { accounts } from '#lib/editors/preferences/accounts.svelte.ts';
    import { createContact } from '#lib/editors/contacts/contacts.svelte.ts';
    import { showContactPage } from '#lib/editors/contacts/contact-space.ts';
    import { findMessages, folderKey, folderOf, type Address, type MailMessage } from './mail.svelte.ts';
    import { saveTo } from './mail-menus.ts';
    import type { MailView } from './mail-view.svelte.ts';

    interface Props {
        mv: MailView;
    }

    let { mv }: Props = $props();

    const m = $derived(mv.detail && mv.detail.id === mv.space.selected ? mv.detail : undefined);
    const folder = $derived(m ? folderOf(m.account, m.folder) : undefined);
    const flags = $derived(
        m ? listOf([m.read ? t('Read') : t('Unread'), ...(m.flagged ? [t('Flagged')] : []), ...(m.answered ? [t('Answered')] : []), ...(m.draft ? [t('Draft')] : []), ...m.keywords]) : ''
    );

    // The thread's other messages in the index, asked for when another message opens.
    let thread = $state.raw<MailMessage[]>([]);
    $effect(() => {
        const id = m?.id;
        const of = m?.thread;
        thread = [];
        if (!id || !of) return;
        void findMessages({ accounts: [], folder: '', thread: of }, 50).then((got) => {
            if (mv.detail?.id === id) thread = (got ?? []).filter((x) => x.id !== id);
        });
    });

    const openContact = (id: string) => void showContactPage(id);

    async function addContact(a: Address) {
        if (await createContact({ name: a.name || a.address, emails: [{ value: a.address, label: '' }] }, t('Add to Contacts'))) await mv.loadContacts();
    }

    function openThread(x: MailMessage) {
        const f = folderOf(x.account, x.folder);
        if (!mv.by_id.has(x.id) && f) mv.show(folderKey(f));
        mv.pk.choose([x.id], x.id);
    }

    const when = (iso: string | null) => (iso ? exact(Date.parse(iso) / 1000) : '');

</script>

{#snippet people(label: string, list: Address[])}
    {#if list.length}
        <div class="ms-heading">{label}</div>
        {#each list as a, i (i)}
            {@const c = mv.contacts.get(a.address.toLowerCase())}
            <div class="ms-person">
                <div class="ms-who">
                    <div class="ms-name" translate="no">{c?.name || a.name || a.address}</div>
                    {#if c?.name || a.name}<div class="ms-address" translate="no">{a.address}</div>{/if}
                </div>
                {#if c}
                    {#if !onWall()}<Button size="xs" compact variant="ghost" icon="lucide:square-user" aria_label={t('Open in Contact Editor')} tooltip={tip('Open their contact in a Contact editor')} onclick={() => openContact(c.id)} />{/if}
                {:else if a.address}
                    <Button size="xs" compact variant="ghost" icon="lucide:user-plus" tooltip={tip('Add to Contacts')} onclick={() => void addContact(a)} />
                {/if}
            </div>
        {/each}
    {/if}
{/snippet}

<div class="ms">
    {#if !m}
        <div class="ms-hint">{t('Select a message to see what’s known of it.')}</div>
    {:else}
        {@render people(t('From'), m.from.address || m.from.name ? [m.from] : [])}
        {@render people(t('To'), m.to)}
        {@render people(t('Cc'), m.cc)}
        {@render people(t('Reply-To'), m.reply_to)}

        <div class="ms-heading">{t('Date')}</div>
        <div class="ms-value">{when(m.date)}</div>
        <div class="ms-heading">{t('Account and folder')}</div>
        <div class="ms-value" translate="no">{accounts.list.find((a) => a.id === m.account)?.name ?? m.account} · {folder?.path ?? m.folder}</div>
        <div class="ms-heading">{t('Size')}</div>
        <div class="ms-value">{bytes(m.size)}</div>
        <div class="ms-heading">{t('Flags')}</div>
        <div class="ms-value">{flags}</div>
        {#if !m.synced}<div class="ms-hint">{t('Not Synced: changed here and not yet sent to its server.')}</div>{/if}

        {#if m.attachments.length}
            <div class="ms-heading">{t('Attachments')}</div>
            {#each m.attachments as a, i (i)}
                <div class="ms-person">
                    <div class="ms-who">
                        <div class="ms-name" translate="no">{a.name}</div>
                        <div class="ms-address">{bytes(a.size)} · {a.type}</div>
                    </div>
                    <Button size="xs" compact variant="ghost" icon="lucide:download" tooltip={tip('Save it to a folder')} onclick={() => saveTo(m.id, [a.name])} />
                </div>
            {/each}
        {/if}

        {#if thread.length}
            <div class="ms-heading">{t('In this thread')}</div>
            {#each thread as x (x.id)}
                <button type="button" class="ms-thread" onclick={() => openThread(x)}>
                    <span class="ms-name" translate="no">{mv.nameOf(x.from)}</span>
                    <span class="ms-address" translate="no">{x.subject}</span>
                </button>
            {/each}
        {/if}

        <CollapsibleSection compact title={t('Headers')} open={false}>
            <div class="ms-headers" translate="no">
                {#each m.headers as h, i (i)}<div class="ms-header"><b>{h.name}:</b> {h.value}</div>{/each}
            </div>
        </CollapsibleSection>
    {/if}
</div>

<style>

    .ms {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        padding:        var(--space-sm);
    }

    .ms-heading {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-medium);
    }

    .ms-person { display: flex; align-items: center; gap: var(--space-xs); }
    .ms-who { flex: 1; min-width: 0; }

    .ms-name, .ms-address {
        display:       block;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ms-name { color: var(--colour-text-primary); }
    .ms-address { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }
    .ms-value { color: var(--colour-text-primary); overflow-wrap: anywhere; }
    .ms-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

    .ms-thread {
        all:           unset;
        display:       block;
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        cursor:        pointer;
    }

    .ms-thread:hover { background: var(--colour-state-hover); }
    .ms-thread:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .ms-headers {
        font-family: var(--font-family-mono);
        font-size:   var(--font-size-xs);
        user-select: text;
    }

    .ms-header { overflow-wrap: anywhere; margin-bottom: var(--space-2xs); }

</style>
