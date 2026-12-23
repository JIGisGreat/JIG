<!-- One chat in a list (docs/editors/chat/chats-list.md), drawn like an agent's row
     (`AgentRow.svelte`): its agent's avatar with the loaded dot, its title, its agent and when it
     was last used, "answering…" while a turn runs, and a pulsing "waiting for you" while its
     agent waits for an answer (docs/editors/window/status-bar.md#system-notifications). Renamed in
     place while `renaming`. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { exact, timeOfDay } from '#lib/app/when.ts';
    import AgentAvatar from '#lib/editors/agents/AgentAvatar.svelte';
    import { findAgent } from './agents.svelte.ts';
    import { approvals, type ChatSummary } from './chats.svelte.ts';
    import { locale } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        chat:           ChatSummary;
        selected?:      boolean;
        /** Indent, for a chat in a folder. */
        depth?:         number;
        renaming?:      boolean;
        /** The new title, or null when renaming was cancelled. */
        onrename?:      (title: string | null) => void;
        onclick?:       (e: MouseEvent) => void;
        ondblclick?:    (e: MouseEvent) => void;
        oncontextmenu?: (e: MouseEvent) => void;
        ondragstart?:   (e: DragEvent) => void;
    }

    let { chat, selected = false, depth = 0, renaming = false, onrename, onclick, ondblclick, oncontextmenu, ondragstart }: Props = $props();

    const agent = $derived(findAgent(chat.agent));
    const updated = $derived(chat.updated ? Date.parse(chat.updated) / 1000 : null);

    /** When it was last used, briefly: the time today, the weekday this week, else the date. */
    const short = $derived.by(() => {
        if (updated == null) return '';
        const d = new Date(updated * 1000);
        const today = new Date();
        today.setHours(0, 0, 0, 0);
        if (d >= today) return timeOfDay(d);
        if (today.getTime() - d.getTime() < 6 * 86_400_000) return d.toLocaleDateString(locale(), { weekday: 'short' });
        return d.toLocaleDateString(locale(), { month: 'short', day: 'numeric', ...(d.getFullYear() !== today.getFullYear() ? { year: 'numeric' } : {}) });
    });

    function focus(node: HTMLElement) {
        const input = node.querySelector('input');
        input?.focus();
        input?.select();
    }

</script>

<div
    class="cr"
    class:is-selected={selected}
    style="--cr-depth: {depth}"
    role="option"
    aria-selected={selected}
    data-chat={chat.id}
    tabindex="0"
    draggable={!renaming}
    {onclick}
    {ondblclick}
    {oncontextmenu}
    {ondragstart}
    onkeydown={(e) => { if (e.key === 'Enter' && !renaming) onclick?.(e as unknown as MouseEvent); }}
>
    {#if agent}
        <AgentAvatar {agent} size="1.75rem" />
    {:else}
        <div class="cr-missing"><Icon icon="lucide:bot-off" size="0.9rem" colour="currentColor" /></div>
    {/if}
    <div class="cr-text">
        {#if renaming}
            <div class="cr-rename" use:focus>
                <TextField compact aria_label={t('Chat title')} value={chat.title}
                    onblur={(e) => onrename?.((e.currentTarget as HTMLInputElement).value)}
                    onkeydown={(e) => {
                        e.stopPropagation();
                        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
                        if (e.key === 'Escape') onrename?.(null);
                    }} />
            </div>
        {:else}
            <div class="cr-top">
                <div class="cr-title">{chat.title || t('New chat')}</div>
                <div class="cr-when" data-tooltip={exact(updated)}>{short}</div>
            </div>
        {/if}
        <div class="cr-sub">
            {#if approvals.list.some((a) => a.chat === chat.id)}
                <span class="cr-asking win-asking"><Icon icon="lucide:shield-question" size="0.8rem" colour="currentColor" /> {t('waiting for you')}</span>
            {:else if chat.running}
                <span class="cr-running">{t('answering…')}</span>
            {:else}
                <span class:is-missing={!agent}>{agent?.name ?? chat.agent_name ?? t('Missing agent')}</span>
            {/if}
        </div>
    </div>
</div>

<style>

    .cr {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-2xs) var(--space-xs);
        padding-inline-start:  calc(var(--space-xs) + var(--cr-depth) * var(--space-md));
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        color:         var(--colour-text-primary);
        font-size:     var(--font-size-xs);
        cursor:        default;
        user-select:   none;
    }

    .cr:hover         { background: var(--colour-state-hover); }
    .cr.is-selected   { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .cr:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    .cr-missing {
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
        width:           1.75rem;
        height:          1.75rem;
        border:          var(--border-width-sm) dashed var(--colour-border-default);
        border-radius:   var(--radius-pill);
        color:           var(--colour-text-tertiary);
    }

    .cr-text {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .cr-top {
        display:     flex;
        align-items: baseline;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .cr-title,
    .cr-sub {
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .cr-title { flex: 1; }

    .cr-when {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
        white-space: nowrap;
    }

    .cr-sub            { color: var(--colour-text-secondary); }
    .cr-sub .is-missing { color: var(--colour-feedback-warning); }
    .cr-running         { color: var(--colour-primary); }

    .cr-asking {
        display:       inline-flex;
        align-items:   center;
        gap:           var(--space-3xs);
        padding-inline-end: var(--space-2xs);
        border-radius: var(--radius-pill);
        color:         var(--colour-feedback-warning-text);
    }

</style>
