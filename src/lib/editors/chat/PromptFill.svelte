<!-- A prompt's variables, filled in before it goes into the Chat composer
     (docs/editors/chat/composer.md): a field per variable, starting at its default, and the text
     it makes. Enter in a field or Insert puts the text in the message; Escape or Cancel leaves the
     message as it was. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { onMount, tick } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import type { PromptAsset } from '#lib/editors/assets/library.svelte.ts';
    import { showPrompt } from '#lib/editors/agents/show.ts';
    import { fillPrompt } from '#lib/editors/prompts/prompts.svelte.ts';
    import VariableValue from '#lib/editors/prompts/VariableValue.svelte';

    interface Props {
        prompt:   PromptAsset;
        oninsert: (text: string) => void;
        oncancel: () => void;
    }

    let { prompt, oninsert, oncancel }: Props = $props();

    // Types whose control shows a value, not a placeholder: it starts at the default.
    const TYPED = new Set(['float', 'int', 'bool']);

    let values = $state<Record<string, unknown>>({});
    let result = $state<{ text: string } | { error: string } | null>(null);
    let form: HTMLDivElement | undefined = $state();

    const given = () => Object.fromEntries(Object.entries($state.snapshot(values)).filter(([, v]) => v !== null && v !== undefined));

    // The text it makes, again whenever a value changes.
    $effect(() => {
        if (prompt.problem) {
            result = { error: prompt.problem };
            return;
        }
        const v = given();
        const timer = setTimeout(async () => (result = await fillPrompt(prompt.key, v)), 200);
        return () => clearTimeout(timer);
    });

    async function insert() {
        if (prompt.problem) return;
        // A text field's value is taken when it's left.
        (document.activeElement as HTMLElement | null)?.blur();
        await tick();
        const r = await fillPrompt(prompt.key, given());
        if ('text' in r) oninsert(r.text);
        else result = r;
    }

    function keys(e: KeyboardEvent) {
        if (e.key === 'Escape') {
            e.preventDefault();
            e.stopPropagation();
            oncancel();
        } else if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
            e.preventDefault();
            e.stopPropagation();
            void insert();
        }
    }

    onMount(() => form?.querySelector<HTMLElement>('.pf-fields :is(input, textarea, button, [tabindex]:not([tabindex="-1"]))')?.focus());

</script>

<!-- Keys are caught on the way down: the fields keep theirs from the editor. -->
<div class="pf" role="group" aria-label={t('Fill in “{name}”', { name: prompt.name })} bind:this={form} onkeydowncapture={keys}>
    <div class="pf-head">
        <Icon icon={prompt.icon || 'lucide:message-square-quote'} size="0.95rem" colour="var(--colour-text-secondary)" />
        <div class="pf-name">{prompt.name}</div>
        {#if !onWall()}<Button size="xs" compact variant="ghost" icon="lucide:pencil" aria_label={t('Edit prompt')} tooltip={tip('Edit it in the Prompts editor')} onclick={() => showPrompt(prompt.key)} />{/if}
        <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Cancel')} tooltip={tip('Cancel ({key})', { key: t('Esc', null, 'key') })} onclick={oncancel} />
    </div>
    {#if prompt.description}<div class="pf-desc">{prompt.description}</div>{/if}

    <!-- A template that can't be filled has nothing to fill in: it says why instead. -->
    <div class="pf-fields" hidden={!!prompt.problem}>
        {#each prompt.variables as v (v.id)}
            <div data-tooltip={v.description || undefined}>
                <VariableValue type={v.type} label={v.name} value={values[v.name] ?? (TYPED.has(v.type) ? v.default : null)}
                    placeholder={v.default !== null && v.default !== undefined ? String(v.default) : ''}
                    onchange={(x) => { values[v.name] = x; }} />
            </div>
        {/each}
    </div>

    {#if result && 'error' in result}
        <div class="pf-problem">{result.error}</div>
    {:else if result}
        <div class="pf-result">{result.text || ' '}</div>
    {/if}

    <div class="pf-actions">
        <Button size="xs" compact variant="ghost" onclick={oncancel}>{t('Cancel')}</Button>
        <Button size="xs" compact variant="solid" icon="lucide:text-cursor-input" tooltip={tip('Put it in the message ({key})', { key: t('Enter', null, 'key') })} disabled={!!prompt.problem} onclick={() => void insert()}>{t('Insert')}</Button>
    </div>
</div>

<style>

    .pf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        padding:        var(--space-xs);
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
        box-shadow:     var(--shadow-lg);
        font-size:      var(--font-size-xs);
    }

    .pf-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .pf-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-weight:   var(--font-weight-semibold);
        font-size:     var(--font-size-sm);
    }

    .pf-desc { color: var(--colour-text-tertiary); }

    .pf-fields {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(14rem, 1fr));
        gap:                   var(--space-2xs);
    }

    .pf-result {
        max-height:    7rem;
        overflow-y:    auto;
        padding:       var(--space-xs) var(--space-sm);
        border-radius: var(--radius-md);
        background:    var(--colour-bg-base);
        color:         var(--colour-text-secondary);
        white-space:   pre-wrap;
        overflow-wrap: anywhere;
    }

    .pf-problem {
        padding:       var(--space-xs) var(--space-sm);
        border-radius: var(--radius-md);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 12%, transparent);
        color:         var(--colour-text-primary);
    }

    .pf-actions {
        display:         flex;
        justify-content: flex-end;
        gap:             var(--space-2xs);
    }

</style>
