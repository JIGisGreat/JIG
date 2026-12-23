<!-- An agent as what an automation runs (docs/automation/automations.md#shape): the agent, the
     message it's sent (with `{field}` filled in from the trigger's event data), and whether its
     reply goes to a new chat for the user to find. Text is saved when the field is left. -->
<script lang="ts">

    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import { agents, loadAgents } from './agents.svelte.ts';

    export interface AgentRun {
        agent?:   string;
        message?: string;
        chat?:    boolean;
    }

    interface Props {
        run:      AgentRun;
        /** Event data fields the message can name. */
        fields:   { value: string; label: string }[];
        onchange: (run: AgentRun, name: string) => void;
    }

    let { run, fields, onchange }: Props = $props();

    void loadAgents();

    const options = $derived([
        ...agents.list.map((a) => ({ value: a.key, label: a.name })),
        ...(run.agent && !agents.list.some((a) => a.key === run.agent) ? [{ value: run.agent, label: t('An agent that’s gone') }] : [])
    ]);

    const set = (change: AgentRun, name: string) => onchange({ agent: run.agent, message: run.message ?? '', chat: run.chat ?? true, ...change }, name);

</script>

<Select compact label={t('Agent')} placeholder={t('Choose an agent')} value={run.agent ?? ''} {options} onchange={(o) => o && o.value !== run.agent && set({ agent: o.value }, t('Change Agent'))} />
<TextArea compact label={t('Message')} placeholder={t('What to ask it')} height="4rem" value={run.message ?? ''}
    onchange={(e) => set({ message: (e.currentTarget as HTMLTextAreaElement).value }, t('Change Message'))}
    onkeydown={(e) => e.stopPropagation()} />
{#if fields.length}
    <div class="at-hint">{t('Write {placeholders} for the trigger’s {fields}.', { placeholders: listOf(fields.map((f) => `{${f.value}}`)), fields: listOf(fields.map((f) => f.label.toLocaleLowerCase(locale()))) })}</div>
{/if}
<Switch compact label={t('Keep the reply in a new chat')} checked={run.chat ?? true} onchange={(v) => set({ chat: v }, v ? t('Keep Replies') : t("Don't Keep Replies"))} />

<style>

    .at-hint {
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

</style>
