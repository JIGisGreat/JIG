<!-- The Skills editor's body: the selected skill's name, description, instructions (the rest of its
     SKILL.md, in the CodeEditor) and the tools it lends an agent that loads it, in the tool picker,
     saved by hand (Ctrl+S). -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import CodeEditor from '#lib/components/CodeEditor.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import DescribedField from '#lib/editors/assets/DescribedField.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { Draft } from '#lib/app/drafts.svelte.ts';
    import ToolPicker from '#lib/editors/chat/ToolPicker.svelte';
    import type { SkillFields } from './skills.svelte.ts';

    interface Props {
        draft: Draft<SkillFields>;
    }

    let { draft }: Props = $props();

    const doc = $derived(draft.doc);

    const text = (e: Event) => (e.currentTarget as HTMLInputElement | HTMLTextAreaElement).value;
    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>

<div class="sk-body">
    <TextField label={t('Name')} value={doc.name} onchange={(e) => draft.change({ name: text(e).trim() || doc.name }, t('Rename Skill'))} onkeydown={stop} />
    <DescribedField describe={{ key: draft.key, name: doc.name, draft: () => $state.snapshot(doc) }} onresult={(description) => draft.change({ description }, t('Change Skill'))}>
        <TextArea label={t('Description')} placeholder={t('When to use it: an agent reads this to decide whether to load it')} height="3.5rem"
            value={doc.description} onchange={(e) => draft.change({ description: text(e) }, t('Change Skill'))} onkeydown={stop} />
    </DescribedField>

    <div class="sk-head">
        <div>{t('Instructions')}</div>
    </div>
    <div class="sk-code">
        <CodeEditor compact wrap line_numbers={false} language="md" aria_label={t('Instructions')}
            placeholder={t('What to do, step by step')}
            value={doc.instructions} onchange={(v) => draft.type({ instructions: v }, t('Change Skill Instructions'))} />
    </div>

    <div class="sk-head">
        <div>{t('Tools it lends')}</div>
    </div>
    <div class="sk-hint">{t('An agent that loads the skill is offered these too, for the rest of its turn, approved as its own tools are.')}</div>
    <ToolPicker value={doc.tools} onchange={(v) => draft.change({ tools: v }, t('Change Skill Tools'))} />
</div>


<style>

    .sk-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        max-width:      52rem;
        margin:         0 auto;
        font-size:      var(--font-size-xs);
    }

    .sk-head {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        margin-top:      var(--space-xs);
        color:           var(--colour-text-secondary);
        font-weight:     var(--font-weight-semibold);
    }

    /* The CodeEditor fills it (position: absolute). */
    .sk-code {
        position:      relative;
        height:        max(16rem, 45vh);
        resize:        vertical;
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-lg);
        overflow:      hidden;
        background:    var(--colour-bg-surface);
    }

    .sk-hint { color: var(--colour-text-tertiary); }

</style>
