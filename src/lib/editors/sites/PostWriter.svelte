<!-- Writing a post (docs/editors/sites/writing-and-undo.md), in place of the list: back to the
     list, its title, and its body in Markdown drawn as Live Preview, each change sent to its record
     once typing settles, an undo step; its other fields are in the sidebar. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import CodeEditor from '#lib/components/CodeEditor.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import type { PostDraft } from './post-draft.svelte.ts';
    import type { SitesView } from './sites-view.svelte.ts';

    interface Props {
        sv:    SitesView;
        draft: PostDraft;
    }

    let { sv, draft }: Props = $props();

    const row = $derived(sv.all.find((r) => r.key === draft.id));
    const out = $derived(row?.status === 'published' || row?.status === 'unlisted');

    async function publish() {
        await draft.flush();
        if (row) await sv.publish(row);
    }

</script>

<div class="pw">
    <div class="pw-bar">
        <Button size="xs" compact variant="ghost" icon="lucide:arrow-left" tooltip={tip('Back to the list ({key})', { key: t('Esc', null, 'key') })} onclick={() => sv.closeWriting()}>{t('All Pages')}</Button>
        <div class="pw-status">{row ? (out ? (row.changed ? t('Published, changed since') : t('Published')) : row.status === 'scheduled' ? t('Scheduled') : t('Draft')) : ''}</div>
        <Button size="xs" compact variant="solid" icon="lucide:send" disabled={!row || (out && !row.changed && !row.behind)} onclick={() => void publish()}>{out ? t('Publish Changes') : t('Publish')}</Button>
    </div>
    {#if draft.missing}
        <div class="pw-missing">{t('This post’s record can’t be read: it was deleted, or the database is away.')}</div>
    {:else if draft.record}
        <div class="pw-page">
            <div class="pw-title" translate="no">
                {#key draft.id}
                    <TextArea bare rows={1} max_height="8rem" aria_label={t('Title')} placeholder={t('Title')} value={draft.fields.title}
                        oninput={(e) => draft.set('title', (e.currentTarget as HTMLTextAreaElement).value)}
                        onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') { e.preventDefault(); (e.currentTarget as HTMLElement).blur(); } }} />
                {/key}
            </div>
            <div class="pw-body" translate="no">
                {#key draft.id}
                    <CodeEditor value={draft.fields.body} language="md" live wrap line_numbers={false} aria_label={t('Body')}
                        placeholder={t('Write in Markdown…')} onsave={() => void draft.flush()} onchange={(v) => draft.set('body', v)} />
                {/key}
            </div>
        </div>
    {/if}
</div>

<style>

    .pw {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
    }

    .pw-bar {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-2xs) var(--space-sm);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
    }

    .pw-status {
        flex:  1;
        color: var(--colour-text-secondary);
    }

    .pw-missing {
        padding: var(--space-lg);
        color:   var(--colour-text-secondary);
    }

    .pw-page {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
        width:          100%;
        max-width:      48rem;
        margin-inline:  auto;
        padding:        var(--space-md) var(--space-md) 0;
    }

    .pw-title {
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
    }

    .pw-title :global(.field-textarea) {
        font-size:   var(--font-size-2xl);
        font-weight: var(--font-weight-semibold);
    }

    .pw-body {
        position:   relative;
        flex:       1;
        min-height: 0;
        margin-top: var(--space-sm);
    }

</style>
