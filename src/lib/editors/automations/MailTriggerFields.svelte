<!-- A Mail received trigger's fields
     (docs/communication/mail/changing-and-sending.md#the-new-mail-trigger): the accounts it takes
     (any when none are chosen), the folder, senders' addresses or domains, text the subject has or
     is, and what happens to mail that came while JIG was off. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import MultiSelect from '#lib/components/MultiSelect.svelte';
    import Select from '#lib/components/Select.svelte';
    import TagInput from '#lib/components/TagInput.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { accounts, loadAccounts } from '#lib/editors/preferences/accounts.svelte.ts';
    import type { Trigger, TriggerInfo } from './automations.svelte.ts';

    interface Props {
        trigger:  TriggerInfo;
        onchange: (changes: Partial<Trigger>) => void;
        /** From's changes are the window's undo steps (`TagInput`'s). */
        window_undo?: boolean;
    }

    let { trigger: tr, onchange, window_undo = false }: Props = $props();

    $effect(() => {
        if (!accounts.loaded) void loadAccounts();
    });

    const options = $derived(accounts.list.filter((a) => a.uses.includes('mail')).map((a) => ({ value: a.id, label: a.name })));

    const SUBJECT = $derived([
        { value: 'has', label: t('Subject has') },
        { value: 'is', label: t('Subject is') }
    ]);

    const MISSED = $derived([
        { value: 'skip', label: t('Skip it'), description: tip('Mail that came while JIG was off is skipped') },
        { value: 'run_each', label: t('Run for each'), description: tip('A run for each message, oldest first, a hundred at most') }
    ]);

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<MultiSelect compact label={t('Accounts')} placeholder={t('Any')} {options} value={tr.accounts ?? []} onchange={(v) => onchange({ accounts: v })} />
<TextField
    compact
    label={t('Folder')}
    placeholder={t('Inbox')}
    helper={tip("A folder's name, or a role such as inbox; the Inbox when empty")}
    value={tr.folder === 'inbox' ? '' : (tr.folder ?? '')}
    onchange={(e) => onchange({ folder: text(e).trim() || 'inbox' })}
    onkeydown={stop}
/>
{#if (tr.folder ?? 'inbox').toLowerCase() !== 'inbox'}
    <div class="mt-note">{t('The Inbox is watched as mail comes; another folder is checked every five minutes, so its runs can start that much later.')}</div>
{/if}
<TagInput
    compact
    {window_undo}
    label={t('From')}
    placeholder={t('Anyone')}
    helper={tip('Addresses, or domains such as @example.com; anyone when empty')}
    value={tr.from ?? []}
    onchange={(v) => onchange({ from: v })}
/>
<div class="mt-row">
    <Select compact aria_label={t('Subject')} options={SUBJECT} value={tr.subject_is ? 'is' : 'has'} onchange={(o) => o && onchange({ subject_is: o.value === 'is' })} />
    <TextField
        compact
        aria_label={t('Subject text')}
        placeholder={t('Any')}
        value={tr.subject ?? ''}
        onchange={(e) => onchange({ subject: text(e) })}
        onkeydown={stop}
    />
</div>
<Select compact label={t('If missed')} options={MISSED} value={tr.missed ?? 'skip'} onchange={(o) => o && onchange({ missed: o.value as Trigger['missed'] })} />
<div class="mt-note">{t('Each new message runs it once. With Skip for a run still going, mail that comes meanwhile is skipped.')}</div>

<style>

    .mt-row {
        display:               grid;
        grid-template-columns: 1fr 1.4fr;
        gap:                   var(--space-2xs);
    }

    .mt-note { color: var(--colour-text-tertiary); }

</style>
