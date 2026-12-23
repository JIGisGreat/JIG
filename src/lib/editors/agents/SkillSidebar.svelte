<!-- The Skills editor's sidebar (N, docs/editors/skills.md#sidebar-n): its catalogue, tags, author,
     licence and copyright (the asset metadata, in its SKILL.md's front matter), the agents that use it, its
     other files, and its size: what loading it adds to a conversation. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import AssetFields from '#lib/editors/assets/AssetFields.svelte';
    import { updateSkill, type SkillAsset } from '#lib/editors/assets/library.svelte.ts';
    import { openInTextEditor } from '#lib/editors/files/files.svelte.ts';
    import type { AssetMeta } from '#lib/graph/types.ts';
    import { showAgent } from './show.ts';
    import { tokens } from './models.svelte.ts';
    import type { Draft } from '#lib/app/drafts.svelte.ts';
    import type { SkillDetail, SkillFields } from './skills.svelte.ts';

    interface Props {
        skill:  SkillAsset;
        /** Its instructions, files and users, once read. */
        detail: SkillDetail | null;
        /** It as it's edited, once read: changes go there, saved with the rest. */
        draft?: Draft<SkillFields>;
    }

    let { skill, detail, draft }: Props = $props();

    const meta = $derived({ ...skill, ...draft?.doc } as unknown as AssetMeta);

    function change(c: Partial<AssetMeta>) {
        const { description: _d, ...rest } = c;
        if (!Object.keys(rest).length) return;
        if (draft) draft.change(rest as Partial<SkillFields>, t('Change Skill'));
        else void updateSkill(skill, rest as Partial<SkillAsset>);
    }

</script>

<div class="ss nowheel" role="complementary" aria-label={t('Skill')}>
    <div class="ss-head">
        <div class="ss-title">{draft?.doc.name ?? skill.name}</div>
        <Button size="xs" compact variant="ghost" icon="lucide:file-text" tooltip={tip('Open its SKILL.md in a Text Editor')} onclick={() => void openInTextEditor(skill.path)}>SKILL.md</Button>
    </div>

    {#key skill.key}
        <AssetFields window_undo {meta} with_description={false} onchange={change} />
    {/key}

    <div class="ss-section">
        <div class="ss-label">{t('Size')}</div>
        {#if detail}
            <div>{t('Its description is in every call of the agents that have it. Loading it adds ≈ {tokens} tokens of instructions.', { tokens: tokens(detail.tokens) })}</div>
        {:else}
            <div class="ss-dim">—</div>
        {/if}
    </div>

    <div class="ss-section">
        <div class="ss-label">{t('Used by')}</div>
        {#if detail?.used_by.length}
            {#each detail.used_by as a (a.key)}
                <button type="button" class="ss-link" data-tooltip={tip('Show it in the Agents editor')} onclick={() => showAgent(a.key)}>
                    <Icon icon="lucide:bot" size="0.95rem" colour="currentColor" />
                    <div>{a.name}</div>
                </button>
            {/each}
        {:else}
            <div class="ss-dim">{detail ? t('No agent has it.') : '—'}</div>
        {/if}
    </div>

    <div class="ss-section">
        <div class="ss-label">{t('Files')}</div>
        {#if detail?.files.length}
            {#each detail.files as f (f)}
                <button type="button" class="ss-link" data-tooltip={tip('Open it in a Text Editor')} onclick={() => void openInTextEditor(`${detail.folder}/${f}`)}>
                    <Icon icon="lucide:file" size="0.95rem" colour="currentColor" />
                    <div class="ss-mono">{f}</div>
                </button>
            {/each}
        {:else}
            <div class="ss-dim">{detail ? t('Only its SKILL.md.') : '—'}</div>
        {/if}
        {#if detail}
            <div class="ss-hint ss-mono" data-tooltip={tip('Its folder')}>{detail.folder}</div>
        {/if}
    </div>
</div>

<style>

    .ss {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .ss-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .ss-title {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-weight:   var(--font-weight-semibold);
        font-size:     var(--font-size-sm);
    }

    .ss-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .ss-label {
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .ss-link {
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

    .ss-link:hover         { background: var(--colour-state-hover); }
    .ss-link:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    .ss-mono { font-family: var(--font-family-mono); overflow-wrap: anywhere; }
    .ss-dim  { color: var(--colour-text-tertiary); }
    .ss-hint { color: var(--colour-text-tertiary); }

</style>
