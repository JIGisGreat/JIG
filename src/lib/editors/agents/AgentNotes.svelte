<!-- The Agents editor's Notes: the user's own notes on an agent, as Blender's custom properties, as
     text, numbers or links. Agents don't read them. -->
<script lang="ts">

    import { newName, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { updateAgent, type AgentInfo, type AgentProperty } from '#lib/editors/chat/agents.svelte.ts';

    interface Props {
        agent: AgentInfo;
    }

    let { agent }: Props = $props();

    const props_list = $derived<AgentProperty[]>(agent.properties ?? []);

    function setProperties(list: AgentProperty[], name = t('Change Note')) {
        if (JSON.stringify(agent.properties ?? null) === JSON.stringify(list)) return;
        void updateAgent(agent, { properties: list }, name);
    }

    function changeProperty(i: number, change: Partial<AgentProperty>) {
        const list = props_list.map((p, n) => (n === i ? { ...p, ...change } : p));
        if (change.type) list[i].value = change.type === 'number' ? Number(list[i].value) || 0 : String(list[i].value ?? '');
        setProperties(list);
    }

    function addProperty() {
        const taken = new Set(props_list.map((p) => p.name));
        let name = newName('Note');
        for (let i = 2; taken.has(name); i++) name = newName('Note {n}', { n: String(i) });
        setProperties([...props_list, { name, type: 'text', value: '' }], t('Add Note'));
    }

    const removeProperty = (i: number) => setProperties(props_list.filter((_, n) => n !== i), t('Remove Note'));

    const link = (v: unknown) => {
        const s = String(v ?? '').trim();
        return /^https?:\/\//i.test(s) ? s : null;
    };

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>

<CollapsibleSection title={t('Notes')} description={tip('Your own notes on it: text, numbers, links. Agents don’t read them.')} open>
    <div class="ab-section">
        {#each props_list as p, i (i)}
            <div class="ab-row">
                <div class="ab-prop-name">
                    <TextField aria_label={t('Note name')} value={p.name} onchange={(e) => changeProperty(i, { name: text(e).trim() || p.name })} onkeydown={stop} />
                </div>
                <div class="ab-prop-type">
                    <Select aria_label={t('Kind')} value={p.type}
                        options={[{ value: 'text', label: t('Text') }, { value: 'number', label: t('Number') }, { value: 'link', label: t('Link') }]}
                        onchange={(o) => o && o.value !== p.type && changeProperty(i, { type: o.value as AgentProperty['type'] })} />
                </div>
                <div class="ab-grow">
                    {#if p.type === 'number'}
                        <NumberField aria_label={t('Value')} value={Number(p.value) || 0} onchange={(v) => changeProperty(i, { value: Number(v) })} />
                    {:else}
                        <TextField aria_label={p.name} placeholder={p.type === 'link' ? t('https://…') : ''} value={String(p.value ?? '')}
                            onchange={(e) => changeProperty(i, { value: text(e) })} onkeydown={stop} />
                    {/if}
                </div>
                {#if p.type === 'link' && link(p.value)}
                    <Button size="sm" variant="ghost" icon="lucide:external-link" tooltip={tip('Open the link in a new tab')}
                        onclick={() => window.open(link(p.value)!, '_blank', 'noopener,noreferrer')} />
                {/if}
                <Button size="sm" variant="ghost" icon="lucide:x" tooltip={tip('Remove the note')} onclick={() => removeProperty(i)} />
            </div>
        {/each}
        <div>
            <Button variant="ghost" icon="lucide:plus" onclick={addProperty}>{t('Add Note')}</Button>
        </div>
    </div>
</CollapsibleSection>

<style>

    .ab-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        font-size:      var(--font-size-xs);
    }

    .ab-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .ab-grow      { flex: 1; min-width: 0; }
    .ab-prop-name { width: 9rem; flex-shrink: 0; }
    .ab-prop-type { width: 6.5rem; flex-shrink: 0; }

</style>
