<!-- The Prompts editor's Try: values for a prompt's variables (view state, not saved) and the saved
     prompt filled in with them, again whenever it or they change, rendered as Markdown if View says
     so, with roughly how many tokens it is. -->
<script lang="ts">

    import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import type { PromptAsset, PromptVariable } from '#lib/editors/assets/library.svelte.ts';
    import { tokens } from '#lib/editors/agents/models.svelte.ts';
    import VariableValue from './VariableValue.svelte';
    import { fillPrompt } from './prompts.svelte.ts';

    interface Props {
        prompt:    PromptAsset;
        variables: PromptVariable[];
        /** It has unsaved changes: what's filled in is the saved prompt. */
        dirty:     boolean;
        markdown:  boolean;
    }

    let { prompt, variables, dirty, markdown }: Props = $props();

    // Types whose Try control shows a value, not a placeholder: it starts at the default.
    const TYPED = new Set(['float', 'int', 'bool']);

    // Values to try it with, by variable name: view state, not saved.
    let trial = $state<Record<string, unknown>>({});
    let result = $state<{ text: string } | { error: string } | null>(null);
    let tried_key = '';

    // Filled again from the saved prompt whenever it or the values change.
    $effect(() => {
        const p = prompt;
        void p.updated;
        if (p.key !== tried_key) {
            tried_key = p.key;
            trial = {};
            result = null;
        }
        // A template with a problem can't be filled: say why without asking.
        if (p.problem) {
            result = { error: p.problem };
            return;
        }
        const values = Object.fromEntries(Object.entries($state.snapshot(trial)).filter(([, v]) => v !== null && v !== undefined));
        const t = setTimeout(async () => {
            const r = await fillPrompt(p.key, values);
            if (prompt.key === p.key) result = r;
        }, 250);
        return () => clearTimeout(t);
    });

    async function copy() {
        if (!result || !('text' in result)) return;
        try {
            await navigator.clipboard.writeText(result.text);
            report('info', rpt('Copied the filled-in prompt.'), {}, 2000);
        } catch {
            report('error', rpt('Couldn’t copy it: the browser didn’t allow it.'));
        }
    }

</script>

<CollapsibleSection title={t('Try')} open>
    <div class="pr-try">
        {#each variables as v (v.id)}
            <VariableValue compact={false} type={v.type} label={v.name} value={trial[v.name] ?? (TYPED.has(v.type) ? v.default : null)}
                placeholder={v.default !== null && v.default !== undefined ? String(v.default) : ''}
                onchange={(x) => (trial[v.name] = x)} />
        {/each}
        <div class="pr-head">
            <div>{dirty ? t('Filled in (as saved)') : t('Filled in')}</div>
            <Button size="xs" compact variant="ghost" icon="lucide:copy" disabled={!result || !('text' in result)} onclick={() => void copy()}>{t('Copy')}</Button>
        </div>
        {#if result && 'error' in result}
            <div class="pr-problem"><div class="pr-problem-text">{result.error}</div></div>
        {:else if result}
            {#if markdown}
                <div class="pr-result pr-result--md"><Markdown compact source={result.text} /></div>
            {:else}
                <div class="pr-result">{result.text || ' '}</div>
            {/if}
            <div class="pr-hint">{t('≈ {tokens} tokens', { tokens: tokens(Math.round(result.text.length / 4)) })}</div>
        {/if}
    </div>
</CollapsibleSection>

<style>

    .pr-try {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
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

    .pr-problem-text { flex: 1; min-width: 0; overflow-wrap: anywhere; }

    .pr-result {
        padding:       var(--space-xs);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-md);
        background:    var(--colour-bg-surface);
        white-space:   pre-wrap;
        overflow-wrap: anywhere;
        max-height:    20rem;
        overflow-y:    auto;
    }

    .pr-result--md { white-space: normal; }

    .pr-hint { color: var(--colour-text-tertiary); }

</style>
