<!-- The Prompts editor's sidebar (N, docs/editors/prompts.md#sidebar-n): its catalogue, tags, author,
     licence and copyright (the asset metadata, in its file's front matter), its size, the workflows and
     agents that use it, and its file. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { showWorkflow } from '#lib/graph/show-workflow.ts';
    import { showAgent } from '#lib/editors/agents/show.ts';
    import AssetFields from '#lib/editors/assets/AssetFields.svelte';
    import { updatePrompt, type PromptAsset } from '#lib/editors/assets/library.svelte.ts';
    import { tokens } from '#lib/editors/agents/models.svelte.ts';
    import { openInTextEditor } from '#lib/editors/files/files.svelte.ts';
    import type { AssetMeta } from '#lib/graph/types.ts';
    import type { Draft } from '#lib/app/drafts.svelte.ts';
    import type { PromptDetail, PromptFields } from './prompts.svelte.ts';

    interface Props {
        prompt: PromptAsset;
        /** Its template and users, once read. */
        detail: PromptDetail | null;
        /** It as it's edited, once read: changes go there, saved with the rest. */
        draft?:  Draft<PromptFields>;
    }

    let { prompt, detail, draft }: Props = $props();

    const meta = $derived({ ...prompt, ...draft?.doc } as unknown as AssetMeta);
    // The template as it's edited, roughly in tokens (four characters each, as the engine counts
    // the saved one's), at least one when it has any text.
    const template = $derived(draft?.doc.template ?? detail?.template);
    const size = $derived(template === undefined ? null : template.trim() ? Math.max(1, Math.round(template.length / 4)) : 0);

    function change(c: Partial<AssetMeta>) {
        const { description: _d, ...rest } = c;
        if (!Object.keys(rest).length) return;
        if (draft) draft.change(rest as Partial<PromptFields>, t('Change Prompt'));
        else void updatePrompt(prompt, rest as Partial<PromptAsset>);
    }

</script>

<div class="ps nowheel" role="complementary" aria-label={t('Prompt')}>
    <div class="ps-head">
        <div class="ps-title">{draft?.doc.name ?? prompt.name}</div>
        <Button size="xs" compact variant="ghost" icon="lucide:file-text" tooltip={tip('Open its file in a Text Editor')} onclick={() => void openInTextEditor(prompt.path)}>{t('File')}</Button>
    </div>

    {#key prompt.key}
        <AssetFields window_undo {meta} with_description={false} onchange={change} />
    {/key}

    <div class="ps-section">
        <div class="ps-label">{t('Size')}</div>
        {#if size}
            <div>{t('About {tokens} tokens, before its variables are filled in.', { tokens: tokens(size) })}</div>
        {:else if size === 0}
            <div class="ps-dim">{t('No template yet')}</div>
        {:else}
            <div class="ps-dim">—</div>
        {/if}
    </div>

    <div class="ps-section">
        <div class="ps-label">{t('Used by')}</div>
        {#if detail?.used_by.length}
            {#each detail.used_by as u (u.id)}
                {#if u.kind === 'agent'}
                    <button type="button" class="ps-link" data-tooltip={tip('Its system prompt: show it in the Agents editor')} onclick={() => showAgent(u.id)}>
                        <Icon icon="lucide:bot" size="0.95rem" colour="currentColor" />
                        <div>{u.name}</div>
                    </button>
                {:else}
                    <button type="button" class="ps-link" data-tooltip={tip('Open it in a node editor')} onclick={() => void showWorkflow(u.id)}>
                        <Icon icon="lucide:workflow" size="0.95rem" colour="currentColor" />
                        <div>{u.name}</div>
                    </button>
                {/if}
            {/each}
        {:else}
            <div class="ps-dim">{detail ? t('No saved workflow links it, and no agent has it as its system prompt.') : '—'}</div>
        {/if}
    </div>

    <div class="ps-section">
        <div class="ps-label">{t('File')}</div>
        <div class="ps-dim ps-mono">{prompt.path}</div>
    </div>
</div>

<style>

    .ps {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .ps-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .ps-title {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-weight:   var(--font-weight-semibold);
        font-size:     var(--font-size-sm);
    }

    .ps-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .ps-label {
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .ps-link {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-3xs) var(--space-2xs);
        border:        none;
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        background:    transparent;
        color:         var(--colour-text-primary);
        font:          inherit;
        text-align:    start;
        cursor:        pointer;
    }

    .ps-link:hover         { background: var(--colour-state-hover); }
    .ps-link:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    .ps-mono { font-family: var(--font-family-mono); overflow-wrap: anywhere; }
    .ps-dim  { color: var(--colour-text-tertiary); }

</style>
