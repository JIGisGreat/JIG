<!-- The Prompts editor's body: the selected prompt's name, description and template (the rest of its
     file, in the CodeEditor, saved with Ctrl+S or once typing settles), its variables and Try. A
     template that can't be read says why, with Escape Braces: the saved one as the engine read it,
     and one being edited as it's typed (`templateProblem`). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import CodeEditor from '#lib/components/CodeEditor.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import DescribedField from '#lib/editors/assets/DescribedField.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { Draft } from '#lib/app/drafts.svelte.ts';
    import type { PromptAsset, PromptVariable } from '#lib/editors/assets/library.svelte.ts';
    import { escapeBraces, templateProblem, type TemplateProblem } from '#lib/utils/format_string.ts';
    import PromptTry from './PromptTry.svelte';
    import PromptVariables from './PromptVariables.svelte';
    import type { PromptFields } from './prompts.svelte.ts';

    interface Props {
        prompt:    PromptAsset;
        draft:     Draft<PromptFields>;
        variables: PromptVariable[];
        /** Try renders the filled-in prompt (View › Render Markdown). */
        markdown:  boolean;
    }

    let { prompt: p, draft, variables, markdown }: Props = $props();

    const doc = $derived(draft.doc);
    // Saved or being edited, the template is read here with the engine's twin of its reading, so
    // the banner says the same in JIG's words either way, never Python's own (the prompt's own `problem`).
    const problem = $derived(said(templateProblem(doc.template)));

    function said(why: TemplateProblem | null): string {
        if (!why) return '';
        const braces = { open: '{{', close: '}}' };
        switch (why.kind) {
            case 'name': return t('“{field}” isn’t a variable: write {open} and {close} for braces in the text', { field: `{${why.raw ?? ''}}`, ...braces });
            case 'single': return t('A single }} isn’t a placeholder’s end: write {open} and {close} for braces in the text', braces);
            case 'inside': return t('A {{ inside a placeholder: write {open} and {close} for braces in the text', braces);
            case 'conversion': return t('A conversion is one letter, then : or }}', braces);
            default: return t('A {{ without its }}: write {open} and {close} for braces in the text', braces);
        }
    }

    const text = (e: Event) => (e.currentTarget as HTMLInputElement | HTMLTextAreaElement).value;
    const stop = (e: KeyboardEvent) => e.stopPropagation();

    /** Doubles the braces that aren't placeholders, in what's typed. */
    function escape() {
        draft.change({ template: escapeBraces(doc.template) }, t('Escape Braces'));
    }

</script>

<div class="pr-body">
    <TextField label={t('Name')} value={doc.name} onchange={(e) => draft.change({ name: text(e).trim() || doc.name }, t('Rename Prompt'))} onkeydown={stop} />
    <DescribedField describe={{ key: draft.key, name: doc.name, draft: () => ({ name: doc.name, description: doc.description, template: doc.template }) }} onresult={(description) => draft.change({ description }, t('Change Prompt'))}>
        <TextArea label={t('Description')} placeholder={t("What it's for: shown in the Add menu and the Resource Manager")} height="3.5rem"
            value={doc.description} onchange={(e) => draft.change({ description: text(e) }, t('Change Prompt'))} onkeydown={stop} />
    </DescribedField>

    <div class="pr-head">
        <div>{t('Template')}</div>
    </div>
    {#if problem}
        <div class="pr-problem">
            <Icon icon="lucide:triangle-alert" size="0.95rem" colour="currentColor" />
            <div class="pr-problem-text">{problem}</div>
            <Button size="xs" compact variant="outline" tooltip={tip("Double every brace that isn't a placeholder, so the text reads as written")} onclick={escape}>{t('Escape Braces')}</Button>
        </div>
    {/if}
    <div class="pr-code">
        <CodeEditor compact wrap line_numbers={false} language="md" aria_label={t('Template')}
            placeholder={t('The prompt’s text. {name} puts a variable in; {open} and {close} are braces.', { name: '{name}', open: '{{', close: '}}' })}
            value={doc.template} onchange={(v) => draft.type({ template: v }, t('Change Prompt Template'))} />
    </div>

    <PromptVariables {draft} {variables} />

    <PromptTry prompt={p} {variables} dirty={draft.dirty} {markdown} />
</div>

<style>

    .pr-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        max-width:      52rem;
        margin:         0 auto;
        font-size:      var(--font-size-xs);
    }

    .pr-head {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        margin-top:      var(--space-xs);
        color:           var(--colour-text-secondary);
        font-weight:     var(--font-weight-semibold);
    }

    .pr-problem {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-md);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
        color:         var(--colour-text-primary);
    }

    .pr-problem > :global(:first-child) { color: var(--colour-feedback-warning); flex-shrink: 0; }
    .pr-problem-text { flex: 1; min-width: 0; overflow-wrap: anywhere; }

    /* The CodeEditor fills it (position: absolute). */
    .pr-code {
        position:      relative;
        height:        max(10rem, 24vh);
        resize:        vertical;
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-lg);
        overflow:      hidden;
        background:    var(--colour-bg-surface);
    }

</style>
