<!-- The Agents editor's body (docs/editors/agents.md#body), after Open WebUI's custom models: how
     the agent is shown (avatar picture or icon, name, description), its chats (greeting and
     background picture), its model, the behaviour it runs and that behaviour's inputs (the model, system
     prompt, written here or a prompt asset with its variables, how the model runs, tools with the approval of those set to
     Default, and skills every agent has, then the behaviour's own as Other Settings, drawn
     with the same widgets as a group instance's), the behaviour's own outputs, and the user's
     notes. A full-page form: regular fields, labels above them, and a section's description
     under its header (8de5 ae2f). Typing is saved once it settles, as one change; every change
     is an undo step. Its Chat and Notes sections are `AgentChat.svelte` and `AgentNotes.svelte`. -->
<script lang="ts">
    import { missingText } from '#lib/app/errors.ts';

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import IconField from '#lib/app/IconField.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import DescribedField from '#lib/editors/assets/DescribedField.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { findPrompt, library, libraryAssets, type PromptVariable } from '#lib/editors/assets/library.svelte.ts';
    import { showPrompt } from '#lib/editors/agents/show.ts';
    import { fillPrompt } from '#lib/editors/prompts/prompts.svelte.ts';
    import VariableValue from '#lib/editors/prompts/VariableValue.svelte';
    import SkillPicker from '#lib/editors/chat/SkillPicker.svelte';
    import ToolPicker from '#lib/editors/chat/ToolPicker.svelte';
    import {
        APPROVALS, chooseAgentPicture, setAgentPicture, skillEntries, toolEntries, updateAgent,
        type AgentInfo, type Approval
    } from '#lib/editors/chat/agents.svelte.ts';
    import { GROUP_ICONS } from '#lib/graph/icons.ts';
    import { described, fixedIds, interfaceInput, notUsedOn, socketType, typeLabel } from '#lib/graph/registry.svelte.ts';
    import { showWorkflow } from '#lib/graph/show-workflow.ts';
    import { modelConnection } from '#lib/graph/models.svelte.ts';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import type { InterfaceSocket, ResolvedSocket, WidgetHints } from '#lib/graph/types.ts';
    import { onDestroy } from 'svelte';
    import AgentAvatar from './AgentAvatar.svelte';
    import AgentChat from './AgentChat.svelte';
    import AgentNotes from './AgentNotes.svelte';
    import ModelToolsWarning from './ModelToolsWarning.svelte';
    import AgentProfile from './AgentProfile.svelte';
    import { knownProfiles } from '#lib/editors/preferences/model-profiles.svelte.ts';

    interface Props {
        agent: AgentInfo;
    }

    let { agent }: Props = $props();

    const ICONS = [...new Set(['lucide:bot', 'lucide:sparkles', 'lucide:brain', 'lucide:graduation-cap', 'lucide:search', 'lucide:pen-line', 'lucide:code', 'lucide:calendar', 'lucide:list-checks', 'lucide:book-open', ...GROUP_ICONS])];

    // Behaviours that can be an agent's (only those, as the engine says).
    const behaviours = $derived.by(() => {
        const found = libraryAssets()
            .filter((a) => a.saved && a.usage === 'behaviour')
            .map((a) => ({ value: a.key, label: a.name }));
        if (!found.some((o) => o.value === agent.behaviour)) found.unshift({ value: agent.behaviour, label: agent.base.name ?? t('A behaviour that’s gone') });
        return found;
    });

    const inputs = $derived(agent.base.inputs ?? []);
    const hints = $derived<Record<string, WidgetHints>>(agent.base.hints ?? {});
    const fixed = $derived(fixedIds('inputs'));
    const extras = $derived(inputs.filter((s) => !fixed.has(s.id)));
    // What its turns give besides the reply (docs/ai/agents/behaviours.md).
    const fixedOut = $derived(fixedIds('outputs'));
    const ownOutputs = $derived((agent.base.outputs ?? []).filter((s) => !fixedOut.has(s.id)));
    const sock = (id: string) => inputs.find((s) => s.id === id);
    /** One of its behaviour's inputs as it's drawn: the Agent node's own are the engine's, named
        translated; the behaviour's others are its author's, as they are. */
    function drawn(s: InterfaceSocket): ResolvedSocket {
        const r = interfaceInput(s, hints[s.id]);
        return fixed.has(s.id) ? { ...r, label: t.node(s.name), description: described(s.description) } : r;
    }
    // How the model is run, from the Agent node's settings (b973), in the Model section.
    const TUNING = ['agent_max_steps', 'agent_temperature', 'agent_context', 'agent_thinking'];
    const tuning = $derived(TUNING.map(sock).filter((s) => s !== undefined));
    // Those its profile sets show its value until the agent sets its own (the engine's `agent_values`).
    const PROFILED: Record<string, string> = { agent_temperature: 'temperature', agent_context: 'context_length' };
    const profiled = $derived(knownProfiles().find((p) => p.id === valueOf('agent_profile'))?.options ?? {});

    // ── System prompt: written here, or a prompt asset's (5927) ──────────────

    const chosen = $derived(agent.prompt ? findPrompt(agent.prompt) : undefined);

    const promptOptions = $derived.by(() => {
        const found = [...library.prompts]
            .sort((a, b) => a.name.localeCompare(b.name))
            .map((p) => ({ value: p.key, label: p.name, description: p.description || undefined }));
        if (agent.prompt && !chosen) found.unshift({ value: agent.prompt, label: t('A prompt that’s gone'), description: undefined });
        return [{ value: '', label: t('Written Here'), description: tip('Typed below, for this agent alone') }, ...found];
    });

    // The chosen prompt as it's sent: filled in with its variables, again when it or they change.
    // Followed as text, so a change to the rest of the agent (dragging Dim) doesn't fill it again,
    // and the last fill stays shown until the next arrives, so typing a value doesn't flicker it.
    let filled = $state<{ text: string } | { error: string } | null>(null);
    const fillWith = $derived(chosen ? JSON.stringify([chosen.key, chosen.updated, agent.prompt_variables ?? {}]) : '');
    $effect(() => {
        if (!fillWith) { filled = null; return; }
        const [key, , values] = JSON.parse(fillWith) as [string, unknown, Record<string, unknown>];
        let live = true;
        void fillPrompt(key, values).then((r) => { if (live) filled = r; });
        return () => { live = false; };
    });

    // Its variables, set for this agent; those left alone follow the prompt's defaults.
    const variables = $derived(chosen?.variables ?? []);
    const variableValue = (v: PromptVariable) => agent.prompt_variables?.[v.id] ?? v.default;

    function setVariable(v: PromptVariable, x: unknown) {
        if (JSON.stringify(x ?? null) === JSON.stringify(variableValue(v) ?? null)) return;
        void updateAgent(agent, { prompt_variables: { [v.id]: x } }, t('Change Prompt Variable'));
    }

    // The approval of its tools set to Default (a996); Default here is Preferences'.
    const toolApprovals = $derived(APPROVALS.map((o) => ({ value: o.value, label: o.label, ...(o.value === 'default' ? { description: tip('Preferences › AI says') } : {}) })));

    // Values typed are saved once typing settles, as one change. They're shown until the saved
    // agent arrives: showing the old value in between moved the cursor to the end (138f).
    let pending = $state<Record<string, unknown>>({});
    let timer: ReturnType<typeof setTimeout> | undefined;

    const valueOf = (id: string) => (id in pending ? pending[id] : agent.values[id]);

    // A setting its model's connection doesn't send is greyed out, its value kept (bdde).
    const on = $derived(modelConnection(String(valueOf('agent_model') ?? ''), 'chat'));
    const unused = (id: string, name: string) => notUsedOn(on, hints[id]?.connections, name);

    function setValue(id: string, v: unknown, now = false) {
        pending = { ...pending, [id]: v };
        clearTimeout(timer);
        if (now) flush();
        else timer = setTimeout(flush, 600);
    }

    function flush() {
        clearTimeout(timer);
        timer = undefined;
        const sent = pending;
        const values = $state.snapshot(sent);
        if (!Object.keys(values).length) return;
        void updateAgent(agent, { values }, t('Change Agent')).finally(() => {
            // Keep what was typed since.
            if (pending === sent) pending = {};
            else pending = Object.fromEntries(Object.entries(pending).filter(([k]) => !(k in sent) || pending[k] !== sent[k]));
        });
    }

    onDestroy(flush);

    function set(key: string, v: unknown, name = t('Change Agent')) {
        if (JSON.stringify((agent as unknown as Record<string, unknown>)[key] ?? null) === JSON.stringify(v ?? null)) return;
        void updateAgent(agent, { [key]: v }, name);
    }

    // The icon and its colour, one step.
    function set_icon(icon: string, colour: string) {
        if ((agent.icon ?? '') === icon && (agent.icon_colour ?? '') === colour) return;
        void updateAgent(agent, { icon: icon || null, icon_colour: colour || null }, t('Change Agent Icon'));
    }

    const text = (e: Event) => (e.currentTarget as HTMLInputElement | HTMLTextAreaElement).value;
    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>

<!-- On a panel as the toolbar and sidebar are when they overlap, so it reads over the background;
     how it looks is the area's (`regionLook`, set by the Agents editor). -->
<div class="ab">
    <div class="ab-identity">
        <div class="ab-avatar">
            <AgentAvatar {agent} size="4.5rem" />
            <div class="ab-avatar-actions">
                <Button size="xs" compact variant="ghost" icon="lucide:image" tooltip={tip('Choose a picture')} onclick={() => chooseAgentPicture(agent, 'avatar')} />
                {#if agent.avatar}
                    <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={tip('Remove the picture: show its icon')} onclick={() => void setAgentPicture(agent, 'avatar', null)} />
                {/if}
            </div>
        </div>
        <div class="ab-names">
            <div class="ab-row ab-bottom">
                <div class="ab-grow">
                    <TextField label={t('Name')} value={agent.name} onchange={(e) => set('name', text(e).trim() || agent.name, t('Rename Agent'))} onkeydown={stop} />
                </div>
                <div class="ab-icon" data-tooltip={agent.avatar ? tip('Shown where there’s no room for its picture') : tip('Shown when it has no picture')}>
                    <IconField label={t('Icon')} title={t('Icon for “{name}”', { name: agent.name })} none={t('No Icon')} none_tip={tip('Show the bot')} placeholder={'lucide:bot'} icons={ICONS}
                        icon={agent.icon ?? ''} colour={agent.icon_colour ?? ''} onchange={set_icon} />
                </div>
            </div>
            <DescribedField describe={{ key: agent.key, name: agent.name }} onresult={(description) => set('description', description)}>
                <TextArea label={t('Description')} placeholder={t('What it’s for: shown in lists, and read by other agents when it’s offered as a tool')} height="3.5rem"
                    value={agent.description ?? ''} onchange={(e) => set('description', text(e))} onkeydown={stop} />
            </DescribedField>
        </div>
    </div>

    <AgentChat {agent} />

    <CollapsibleSection title={t('Model')} open>
        <div class="ab-section">
            {#if sock('agent_model')}
                <SocketWidget compact={false} socket={drawn(sock('agent_model')!)} value={valueOf('agent_model') ?? ''} onchange={(v) => setValue('agent_model', v)} />
                <ModelToolsWarning model={String(valueOf('agent_model') ?? '')} />
            {/if}
            {#if sock('agent_profile')}
                <AgentProfile model={String(valueOf('agent_model') ?? '')} value={String(valueOf('agent_profile') ?? '')} onchange={(v) => setValue('agent_profile', v, true)} />
            {/if}
            <div class="ab-row ab-bottom">
                <div class="ab-grow">
                    <Select label={t('Behaviour')} value={agent.behaviour} options={behaviours}
                        onchange={(o) => o && o.value !== agent.behaviour && set('behaviour', o.value, t('Change Behaviour'))} />
                </div>
                <Button size="md" variant="ghost" icon="lucide:external-link" tooltip={tip('Open the behaviour in a node editor')}
                    disabled={!agent.base.workflow} onclick={() => agent.base.workflow && showWorkflow(agent.base.workflow.id)} />
            </div>
            {#if agent.base.missing}
                <div class="ab-warn">{missingText(agent.base)}</div>
            {/if}
            {#if sock('agent_system')}
                <div class="ab-row ab-bottom">
                    <div class="ab-grow">
                        <Select label={t('System Prompt')} value={agent.prompt ?? ''} options={promptOptions}
                            onchange={(o) => o && set('prompt', o.value || null, t('Change System Prompt'))} />
                    </div>
                    {#if agent.prompt}
                        <Button size="md" variant="ghost" icon="lucide:external-link" tooltip={tip('Open the prompt in the Prompts editor')}
                            disabled={!chosen} onclick={() => chosen && showPrompt(chosen.key)} />
                    {/if}
                </div>
                {#if !agent.prompt}
                    <TextArea aria_label={t('System Prompt')} placeholder={t('Who the agent is and how it works')} height="10rem"
                        value={String(valueOf('agent_system') ?? '')} oninput={(e) => setValue('agent_system', text(e))} onblur={flush} onkeydown={stop} />
                {:else if !chosen}
                    <div class="ab-warn">{t('The prompt is gone: its chats can’t run until another is chosen.')}</div>
                {:else}
                    {#if variables.length}
                        <div class="ab-grid">
                            {#each variables as v (v.id)}
                                <div data-tooltip={v.description || undefined}>
                                    <VariableValue compact={false} type={v.type} label={v.name} value={variableValue(v)}
                                        onchange={(x) => setVariable(v, x)} />
                                </div>
                            {/each}
                        </div>
                    {/if}
                    {#if filled && 'error' in filled}
                    <div class="ab-warn">{filled.error}</div>
                    {:else}
                        <TextArea aria_label={t('The prompt as it’s sent')} readonly height="10rem" value={filled?.text ?? ''}
                            helper={tip('As it’s sent, with its variables. Change the text in the Prompts editor (Open, above), or pick Written Here.')} />
                    {/if}
                {/if}
            {/if}
            {#if tuning.length}
                <div class="ab-grid">
                    {#each tuning as s (s.id)}
                        {@const d = drawn(s)}
                        {@const why = unused(s.id, d.label)}
                        <div class:ab-unused={why} data-tooltip={why ? tip('{description}\nNot used: {why}', { description: d.description ?? '', why }) : d.description}>
                            <SocketWidget compact={false} socket={d} value={valueOf(s.id) ?? profiled[PROFILED[s.id]] ?? s.default} onchange={(v) => setValue(s.id, v)} />
                        </div>
                    {/each}
                </div>
            {/if}
        </div>
    </CollapsibleSection>

    {#if sock('agent_tools')}
        <CollapsibleSection title={t('Tools')} description={tip('Tools that change things ask before they run, as each one’s Ask says; Default follows Approval.')} open>
            <div class="ab-section">
                <div class="ab-approval">
                    <Select label={t('Approval')} value={agent.tool_approval ?? 'default'} options={toolApprovals}
                        onchange={(o) => o && set('tool_approval', o.value as Approval, t('Change Tool Approval'))} />
                </div>
                <ToolPicker value={toolEntries(valueOf('agent_tools'))} onchange={(v) => setValue('agent_tools', v, true)} />
            </div>
        </CollapsibleSection>
    {/if}
    {#if sock('agent_skills')}
        <CollapsibleSection title={t('Skills')} open>
            <SkillPicker value={skillEntries(valueOf('agent_skills'))} onchange={(v) => setValue('agent_skills', v, true)} />
        </CollapsibleSection>
    {/if}

    {#if extras.length}
        <CollapsibleSection title={t('Other Settings')} description={tip('The behaviour’s own settings.')} open>
            <div class="ab-section">
                {#each extras as s (s.id)}
                    <SocketWidget compact={false} socket={interfaceInput(s, hints[s.id])} value={valueOf(s.id) ?? s.default} onchange={(v) => setValue(s.id, v)} />
                    {#if s.description}<div class="ab-hint">{s.description}</div>{/if}
                {/each}
            </div>
        </CollapsibleSection>
    {/if}

    {#if ownOutputs.length}
        <CollapsibleSection title={t('Other Outputs')} description={tip('What each turn gives besides the reply. A chat’s sidebar shows them with it.')} open>
            <div class="ab-section">
                {#each ownOutputs as s (s.id)}
                    <div class="ab-row" data-tooltip={s.description}>
                        <div class="ab-dot" style="--ab-dot: {socketType(s.type).colour}"></div>
                        <div class="ab-grow">{s.name}</div>
                        <div class="ab-hint">{typeLabel(socketType(s.type))}</div>
                    </div>
                    {#if s.description}<div class="ab-hint">{s.description}</div>{/if}
                {/each}
            </div>
        </CollapsibleSection>
    {/if}

    <AgentNotes {agent} />
</div>

<style>

    .ab {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        width:          100%;
        max-width:      46rem;
        margin:         0 auto;
        padding:        var(--space-md);
        min-width:      0;
        border-radius:  var(--radius-md);
        background:     color-mix(in srgb, var(--colour-bg-surface) var(--region-opacity), transparent);
        backdrop-filter: blur(var(--region-blur));
        font-size:      var(--font-size-xs);
    }

    .ab-identity {
        display:     flex;
        gap:         var(--space-md);
        align-items: flex-start;
    }

    .ab-avatar {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-2xs);
    }

    .ab-avatar-actions { display: flex; }

    .ab-names {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        flex:           1;
        min-width:      0;
    }

    /* A section's body is the design system's larger text. */
    /* A setting the model's connection doesn't send (docs/ai/models/nodes.md#options). */
    .ab-unused { opacity: var(--opacity-50, 0.5); }

    .ab-grid {
        display:               grid;
        grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr));
        align-items:           end;
        gap:                   var(--space-sm);
    }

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

    .ab-bottom { align-items: flex-end; }

    .ab-icon      { flex-shrink: 0; }
    .ab-grow      { flex: 1; min-width: 0; }
    .ab-approval  { max-width: 16rem; }

    .ab-hint { color: var(--colour-text-tertiary); }

    .ab-dot {
        flex-shrink:   0;
        width:         var(--space-sm);
        height:        var(--space-sm);
        border-radius: var(--radius-circle);
        background:    var(--ab-dot);
    }
    .ab-warn { color: var(--colour-feedback-warning); }

</style>
