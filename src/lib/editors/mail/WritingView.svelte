<!-- What's being written, in the body's message column (docs/editors/mail.md#writing): From, To,
     Cc and Bcc with contacts suggested, the subject, the text, plain, and the attachments, picked
     in the file dialog or dragged from a File Browser. Saved to Drafts as it's typed; Send
     (Ctrl+Enter), Discard, and Close, which keeps the draft. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
    import { baseName, FILE_DRAG_TYPE, fileInfo } from '#lib/editors/files/files.svelte.ts';
    import { accounts, loadAccounts } from '#lib/editors/preferences/accounts.svelte.ts';
    import RecipientField from './RecipientField.svelte';
    import type { MailView } from './mail-view.svelte.ts';
    import type { Writing } from './writing.svelte.ts';

    interface Props {
        mv: MailView;
        w:  Writing;
    }

    let { mv, w }: Props = $props();

    if (!accounts.loaded) void loadAccounts();

    const from = $derived(
        accounts.list
            .filter((a) => a.uses.includes('mail') || a.id === w.account)
            .map((a) => ({ value: a.id, label: a.email ? `${a.name} <${a.email}>` : a.name }))
    );
    // A new message before the folders came: from the first account with mail.
    $effect(() => {
        if (!w.account && from.length) w.account = from[0].value;
    });
    const people = $derived([...mv.contacts].map(([address, c]) => ({ name: c.name, address })));

    const status = $derived(
        ({ new: '', changed: '', saving: t('Saving…'), saved: w.draft ? t('Saved in Drafts') : '', failed: t("Couldn't save the draft"), sending: t('Sending…') })[w.status]
    );

    let root: HTMLDivElement | undefined = $state();

    // Opened, the place to start typing: To for a new message, the text above a reply's quote.
    $effect(() => {
        void w;
        const r = root;
        untrack(() => {
            const at = w.to.trim() ? 'textarea' : '[data-to-field] input';
            const el = r?.querySelector<HTMLInputElement | HTMLTextAreaElement>(at);
            el?.focus();
            if (el instanceof HTMLTextAreaElement) el.setSelectionRange(0, 0);
        });
    });

    function keydown(e: KeyboardEvent) {
        if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
            e.preventDefault();
            e.stopPropagation();
            void mv.sendWriting();
        }
    }

    function pick() {
        chooseFile({ title: t('Attach a File'), action: t('Attach'), action_icon: 'lucide:paperclip', mode: 'open', onpick: (path) => w.attach([path]) });
    }

    let dropping = $state(false);

    function dragover(e: DragEvent) {
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        e.stopPropagation();
        e.dataTransfer.dropEffect = 'copy';
        dropping = true;
    }

    /** Files dragged from a File Browser are attached; folders are passed over. */
    async function drop(e: DragEvent) {
        dropping = false;
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        e.stopPropagation();
        const paths = JSON.parse(e.dataTransfer.getData(FILE_DRAG_TYPE) || '[]') as string[];
        const infos = await Promise.all(paths.map((p) => fileInfo(p).catch(() => null)));
        w.attach(infos.flatMap((info) => (info?.kind === 'file' ? [info.path] : [])));
    }

    const set = (k: 'to' | 'cc' | 'bcc' | 'subject' | 'text', v: string) => {
        w[k] = v;
        w.changed();
    };

</script>

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<div class="wv" class:is-dropping={dropping} role="region" aria-label={t('New message')} bind:this={root}
    onkeydown={keydown} ondragover={dragover} ondragleave={() => (dropping = false)} ondrop={(e) => void drop(e)}>
    <div class="wv-bar">
        <Button size="sm" variant="solid" icon="lucide:send" disabled={w.busy} tooltip={tip('Send it ({key}). It can’t be undone.', { key: t('Ctrl+Enter', null, 'key') })}
            onclick={() => void mv.sendWriting()}>{t('Send')}</Button>
        <Button size="sm" variant="ghost" icon="lucide:paperclip" onclick={pick}>{t('Attach…')}</Button>
        <div class="wv-status" aria-live="polite">{status}</div>
        <Button size="sm" variant="ghost" icon="lucide:trash-2" disabled={w.status === 'sending'} tooltip={tip('Delete the draft: it goes to the Trash')} onclick={() => void mv.discardWriting()}>{t('Discard')}</Button>
        <Button size="sm" variant="ghost" icon="lucide:x" disabled={w.status === 'sending'} tooltip={tip('Close it, keeping the draft in Drafts')} onclick={() => void mv.closeWriting()} />
    </div>
    <div class="wv-fields">
        {#if from.length > 1}
            <Select compact label={t('From')} options={from} value={w.account} onchange={(o) => { if (o && o.value !== w.account) { w.account = o.value; w.changed(); } }} />
        {/if}
        <div class="wv-to" data-to-field>
            <RecipientField label={t('To')} value={w.to} {people} onchange={(v) => set('to', v)} />
            {#if !w.copies}
                <Button size="xs" compact variant="ghost" onclick={() => (w.copies = true)}>{t('Cc / Bcc')}</Button>
            {/if}
        </div>
        {#if w.copies}
            <RecipientField label={t('Cc')} value={w.cc} {people} onchange={(v) => set('cc', v)} />
            <RecipientField label={t('Bcc')} value={w.bcc} {people} onchange={(v) => set('bcc', v)} />
        {/if}
        <TextField compact label={t('Subject')} value={w.subject} oninput={(e) => set('subject', (e.currentTarget as HTMLInputElement).value)} />
    </div>
    <div class="wv-text">
        <TextArea bare aria_label={t('The message')} value={w.text} resize="none" height="100%" oninput={(e) => set('text', (e.currentTarget as HTMLTextAreaElement).value)} />
    </div>
    {#if w.kept.length || w.files.length}
        <div class="wv-files">
            {#each w.kept as a (a.name)}
                <div class="wv-file">
                    <Icon icon="lucide:paperclip" size="0.8rem" colour="currentColor" />
                    <div class="wv-file-name" translate="no">{a.name}</div>
                    <div class="wv-file-size">{bytes(a.size)}</div>
                    <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={tip('Take it off')} onclick={() => w.drop(a.name)} />
                </div>
            {/each}
            {#each w.files as path (path)}
                <div class="wv-file">
                    <Icon icon="lucide:paperclip" size="0.8rem" colour="currentColor" />
                    <div class="wv-file-name" translate="no">{baseName(path)}</div>
                    <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={tip('Take it off')} onclick={() => w.unattach(path)} />
                </div>
            {/each}
        </div>
    {/if}
</div>

<style>

    .wv {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

    .wv.is-dropping { outline: var(--border-width-md) dashed var(--colour-primary); outline-offset: calc(-1 * var(--border-width-md)); }

    .wv-bar {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        padding:     var(--space-xs) var(--space-sm);
    }

    .wv-status {
        flex:      1;
        min-width: 0;
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-sm);
        text-align: end;
    }

    .wv-fields {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        padding:        0 var(--space-sm) var(--space-xs);
        border-bottom:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .wv-to {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .wv-to > :global(:first-child) { flex: 1; min-width: 0; }

    .wv-text {
        display:    flex;
        flex:       1;
        min-height: 0;
        padding:    var(--space-xs) var(--space-sm);
    }

    .wv-text > :global(*) { flex: 1; }

    .wv-files {
        display:     flex;
        flex-wrap:   wrap;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-xs) var(--space-md);
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .wv-file {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        max-width:     16rem;
        padding-inline-start:  var(--space-xs);
        border-radius: var(--radius-sm);
        background:    var(--colour-state-hover);
        color:         var(--colour-text-secondary);
    }

    .wv-file-name {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .wv-file-size { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
