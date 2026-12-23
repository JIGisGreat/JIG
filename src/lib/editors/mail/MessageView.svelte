<!-- The message open (docs/editors/mail.md#layout): its subject, then its text, plain or HTML, and
     its attachments below, each saved to a folder. HTML is the engine's page in a frame where
     nothing can run, its links opening in a new tab; pictures from the web wait for Show Pictures
     unless Pictures from the Web is Never Ask. Several selected show how many, with the Message
     menu's changes as buttons. Shown a moment, an unread message is marked read. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { webPictures } from '#lib/components/web-pictures.svelte.ts';
    import { pageUrl } from './mail.svelte.ts';
    import PageFrame from './PageFrame.svelte';
    import { isDraft, saveTo } from './mail-menus.ts';
    import type { MailView } from './mail-view.svelte.ts';

    interface Props {
        mv: MailView;
    }

    let { mv }: Props = $props();

    const m = $derived(mv.detail && mv.detail.id === mv.space.selected ? mv.detail : undefined);
    const shown = $derived(!!m && (webPictures.ask === 'never' || mv.pictures.includes(m.id)));

    $effect(() => {
        const id = m?.id;
        if (!id || mv.pk.many) return;
        const tk = setTimeout(() => mv.markShown(id), 600);
        return () => clearTimeout(tk);
    });

    /** Plain text in pieces, its web addresses as links. */
    const pieces = (text: string) => text.split(/(https?:\/\/[^\s<>"')\]]+)/g);

</script>

<div class="mm" role="region" aria-label={t('Message')}>
    {#if mv.pk.many}
        <div class="mm-many">
            <Icon icon="lucide:mails" size="2rem" colour="var(--colour-text-tertiary)" />
            <div>{t(['{n} message selected', '{n} messages selected'], { n: mv.chosen.length })}</div>
            <div class="mm-actions">
                <Button size="sm" variant="ghost" icon="lucide:mail-open" onclick={() => void mv.toggleRead()}>{mv.chosen.every((x) => x.read) ? t('Mark as Unread') : t('Mark as Read')}</Button>
                <Button size="sm" variant="ghost" icon="lucide:flag" onclick={() => void mv.toggleFlag()}>{mv.chosen.every((x) => x.flagged) ? t('Remove Flag') : t('Flag')}</Button>
                <Button size="sm" variant="ghost" icon="lucide:archive" onclick={() => void mv.archive()}>{t('Archive')}</Button>
                <Button size="sm" variant="ghost" icon="lucide:shield-alert" onclick={() => void mv.junk()}>{t('Junk')}</Button>
                <Button size="sm" variant="ghost" icon="lucide:trash-2" onclick={() => mv.remove()}>{t('Delete')}</Button>
            </div>
        </div>
    {:else if !mv.space.selected}
        <div class="mm-empty">{t('Select a message to read it.')}</div>
    {:else if !m}
        <div class="mm-empty">{t('Opening…')}</div>
    {:else}
        <div class="mm-subject" translate="no">{m.subject || t('(No subject)')}</div>
        <div class="mm-people">
            {#if m.from.address || m.from.name}
                <div class="mm-person"><span class="mm-label">{t('From')}</span><span class="mm-who" translate="no" data-tooltip={m.from.address}>{mv.nameOf(m.from)}</span></div>
            {/if}
            {#if m.to.length}
                <div class="mm-person"><span class="mm-label">{t('To')}</span><span class="mm-who" translate="no">{m.to.map((x) => mv.nameOf(x)).join(', ')}</span></div>
            {/if}
        </div>
        {#if isDraft(m)}
            <div class="mm-pictures">
                <Icon icon="lucide:file-pen" size="0.9rem" colour="currentColor" />
                <div class="mm-grow">{t('This is a draft.')}</div>
                <Button size="xs" compact variant="ghost" icon="lucide:pencil" onclick={() => void mv.editDraft(m.id)}>{t('Edit')}</Button>
            </div>
        {/if}
        {#if m.web_pictures && !shown}
            <div class="mm-pictures">
                <Icon icon="lucide:image-off" size="0.9rem" colour="currentColor" />
                <div class="mm-grow">{t('Pictures from the web are hidden: loading them tells the sender you read it.')}</div>
                <Button size="xs" compact variant="ghost" onclick={() => (mv.pictures = [...mv.pictures, m.id])}>{t('Show Pictures')}</Button>
            </div>
        {/if}
        {#if m.has_html}
            <!-- Nothing in it runs or reaches the page: the engine's policy and the sandbox both
                 keep scripts and forms out, and let only links open. -->
            <PageFrame class="mm-frame" title={t('The message')} url={pageUrl(m.id, shown)} />
        {:else}
            <div class="mm-text" translate="no">{#each pieces(m.text) as p, i (i)}{#if i % 2}<a href={p} target="_blank" rel="noopener noreferrer">{p}</a>{:else}{p}{/if}{/each}</div>
        {/if}
        {#if m.attachments.length}
            <div class="mm-files">
                {#each m.attachments as a, i (i)}
                    <div class="mm-file">
                        <Icon icon="lucide:paperclip" size="0.8rem" colour="currentColor" />
                        <div class="mm-file-name" translate="no">{a.name}</div>
                        <div class="mm-file-size">{bytes(a.size)}</div>
                        <Button size="xs" compact variant="ghost" icon="lucide:download" tooltip={tip('Save it to a folder')} onclick={() => saveTo(m.id, [a.name])} />
                    </div>
                {/each}
                {#if m.attachments.length > 1}
                    <Button size="xs" compact variant="ghost" icon="lucide:download" onclick={() => saveTo(m.id)}>{t('Save All…')}</Button>
                {/if}
            </div>
        {/if}
    {/if}
</div>

<style>

    .mm {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

    .mm-subject {
        padding:     var(--space-sm) var(--space-md);
        color:       var(--colour-text-primary);
        font-size:   var(--font-size-lg);
        font-weight: var(--font-weight-semibold);
        overflow-wrap: anywhere;
    }

    .mm-people {
        padding:   0 var(--space-md) var(--space-xs);
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-sm);
    }

    .mm-person { display: flex; gap: var(--space-xs); }
    .mm-label  { flex: none; min-width: 2.5em; color: var(--colour-text-tertiary); }
    .mm-who    { min-width: 0; overflow-wrap: anywhere; }

    .mm-pictures {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        margin:        0 var(--space-md) var(--space-xs);
        padding:       var(--space-2xs) var(--space-sm);
        border-radius: var(--radius-sm);
        background:    var(--colour-state-hover);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-sm);
    }

    .mm-grow { flex: 1; min-width: 0; }

    .mm :global(.mm-frame) {
        flex:       1;
        min-height: 0;
        width:      100%;
        border:     none;
        /* Mail is written for a white page, as `mail/page.py` gives it. */
        background: #fff;
    }

    .mm-text {
        flex:          1;
        min-height:    0;
        overflow-y:    auto;
        padding:       var(--space-xs) var(--space-md) var(--space-md);
        color:         var(--colour-text-primary);
        white-space:   pre-wrap;
        overflow-wrap: anywhere;
        user-select:   text;
    }

    .mm-text a { color: var(--colour-primary); }

    .mm-files {
        display:     flex;
        flex-wrap:   wrap;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-xs) var(--space-md);
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .mm-file {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        max-width:     16rem;
        padding-inline-start:  var(--space-xs);
        border-radius: var(--radius-sm);
        background:    var(--colour-state-hover);
        color:         var(--colour-text-secondary);
    }

    .mm-file-name {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .mm-file-size { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

    .mm-empty, .mm-many {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        flex:            1;
        color:           var(--colour-text-tertiary);
    }

    .mm-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: var(--space-2xs); }

</style>
