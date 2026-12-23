<!-- A prompt's variables, in the Prompts editor's body (docs/editors/prompts.md): each one's name,
     type, default and description. Those only found in the template are declared by changing them;
     renaming one renames its placeholders too. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { Draft } from '#lib/app/drafts.svelte.ts';
    import type { PromptVariable } from '#lib/editors/assets/library.svelte.ts';
    import { socketType, typeLabel } from '#lib/graph/registry.svelte.ts';
    import { renamePlaceholder, usedNames } from '#lib/utils/format_string.ts';
    import VariableValue from './VariableValue.svelte';
    import type { PromptFields } from './prompts.svelte.ts';

    interface Props {
        draft:     Draft<PromptFields>;
        /** Declared and found in the template. */
        variables: PromptVariable[];
    }

    let { draft, variables }: Props = $props();

    const TYPES = ['string', 'float', 'int', 'bool', 'json', 'any'];
    const typeOptions = $derived(TYPES.map((id) => ({ value: id, label: typeLabel(socketType(id)) || id })));

    type Declared = PromptFields['variables'][number];

    const doc = $derived(draft.doc);
    /** Names the template uses: a declared variable that isn't one is noted. */
    const used = $derived(usedNames(doc.template));

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => e.stopPropagation();

    /** The declared variables with `v` changed; a variable only found in the template is
        declared by changing it. */
    function withChange(v: PromptVariable, change: Partial<Declared>): Declared[] {
        const list = doc.variables;
        const i = list.findIndex((x) => x.id === v.id);
        const entry = i >= 0 ? list[i] : { id: v.id, name: v.name, type: v.type, default: null, description: '' };
        const next = { ...entry, ...change };
        return i >= 0 ? list.map((x, n) => (n === i ? next : x)) : [...list, next];
    }

    function changeVariable(v: PromptVariable, change: Partial<Declared>) {
        const key = Object.keys(change)[0] as keyof Declared;
        if (JSON.stringify(v[key] ?? null) === JSON.stringify(change[key] ?? null)) return;
        // A default of another type wouldn't fit.
        if (change.type) change = { ...change, default: null };
        draft.change({ variables: withChange(v, change) }, t('Change Variable'));
    }

    /** Rename a variable and its placeholders in the template. Its socket id stays, so links
        to it in workflows keep working. */
    function renameVariable(v: PromptVariable, name: string) {
        name = name.trim();
        if (!name || name === v.name) return;
        draft.change({ variables: withChange(v, { name }), template: renamePlaceholder(doc.template, v.name, name) }, t('Rename Variable'));
    }

    function addVariable() {
        const names = new Set(variables.flatMap((v) => [v.name, v.id]));
        let name = 'variable';
        for (let n = 2; names.has(name); n++) name = `variable_${n}`;
        draft.change({ variables: [...doc.variables, { id: name, name, type: 'string', default: null, description: '' }] }, t('Add Variable'));
    }

    function removeVariable(v: PromptVariable) {
        draft.change({ variables: doc.variables.filter((x) => x.id !== v.id) }, t('Remove Variable'));
    }

</script>

<div class="pr-head">
    <div>{t('Variables')}</div>
    <Button size="xs" compact variant="ghost" icon="lucide:plus" tooltip={tip('Declare a variable')} onclick={addVariable}>{t('Add')}</Button>
</div>
{#each variables as v (v.id)}
    <div class="pr-var">
        <div class="pr-var-row">
            <div class="pr-var-name">
                <TextField label={t('Name')} value={v.name} onchange={(e) => void renameVariable(v, text(e))} onkeydown={stop} />
            </div>
            <div class="pr-var-type">
                <Select label={t('Type')} options={typeOptions} value={v.type} onchange={(o) => o && changeVariable(v, { type: o.value })} />
            </div>
            <div class="pr-var-default">
                <VariableValue compact={false} type={v.type} label={t('Default')} value={v.default} onchange={(d) => changeVariable(v, { default: d })} />
            </div>
            {#if !v.found}
                <Button size="sm" variant="ghost" icon="lucide:x" tooltip={used.has(v.name) ? tip('Stop declaring it: it stays a text variable while the template uses it') : tip('Remove')} onclick={() => removeVariable(v)} />
            {/if}
        </div>
        <TextField label={t('Description')} placeholder={t('Shown as its socket’s tooltip')} value={v.description} onchange={(e) => changeVariable(v, { description: text(e) })} onkeydown={stop} />
        {#if v.found}
            <div class="pr-note">{t('From the template: text, with no default. Change it to declare it.')}</div>
        {:else if !used.has(v.name)}
            <div class="pr-note">{t('Not in the template: write {placeholder} where it goes.', { placeholder: `{${v.name}}` })}</div>
        {/if}
    </div>
{:else}
    <div class="pr-hint">{t('Put a name in braces in the template, {example}, to make a variable. Each one is an input socket where the prompt is used.', { example: '{topic}' })}</div>
{/each}

<style>

    .pr-head {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        margin-top:      var(--space-xs);
        color:           var(--colour-text-secondary);
        font-weight:     var(--font-weight-semibold);
    }

    .pr-var {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-sm);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
    }

    .pr-var-row {
        display:     flex;
        flex-wrap:   wrap;
        align-items: flex-end;
        gap:         var(--space-xs);
    }

    .pr-var-name    { flex: 2 1 10rem; min-width: 0; }
    .pr-var-type    { flex: 1 1 7rem; min-width: 0; }
    .pr-var-default { flex: 2 1 10rem; min-width: 0; }

    .pr-note { color: var(--colour-text-tertiary); }
    .pr-hint { color: var(--colour-text-tertiary); }

</style>
