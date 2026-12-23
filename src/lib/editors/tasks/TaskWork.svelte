<!-- The Task editor's Chats and Runs (docs/editors/task.md#chats-and-runs): the chats whose agents
     worked on the task, and the runs that did it or changed it, each opening to what its nodes did. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { exact, relative } from '#lib/app/when.ts';
    import { chatTitle, showChat } from '#lib/editors/chat/chats.svelte.ts';
    import RunRow from '#lib/editors/info/RunRow.svelte';
    import { workOf } from './task-work.ts';
    import { setSection, taskSpace, type Task } from './tasks.svelte.ts';

    interface Props {
        area: AreaLeaf;
        task: Task;
    }

    let { area, task: tk }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = taskSpace(area);

    const work = $derived(workOf(tk));

    const toggle = (open: boolean) => {
        setSection(space, 'work', open);
    };

</script>

<CollapsibleSection title={t('Chats and Runs')} description={tip('What agents and workflows did for it')}
    open={!space.closed.includes('work')} ontoggle={toggle}>
    {#if !work.chats.length && !work.runs.length}
        <div class="tk-hint">{t('Nothing yet. Run it, or assign it to an agent and run it; a chat whose agent changes it is listed here too.')}</div>
    {/if}
    <div class="tk-rows">
        {#each work.chats as c (c.id)}
            <div class="tk-work">
                <div class="tk-row">
                    <Icon icon="lucide:message-square" size="0.9rem" colour="var(--colour-text-secondary)" />
                    <button type="button" class="tk-link tk-row-title" data-tooltip={tip('Open the chat')} onclick={() => void showChat(c.id)}>{chatTitle(c.id)}</button>
                    <div class="tk-hint">
                        {[c.agent, c.changes.length ? t(['{n} change', '{n} changes'], { n: c.changes.length }) : '', c.at ? relative(c.at) : ''].filter(Boolean).join(' · ')}
                    </div>
                </div>
                {#if c.changes.length}<div class="tk-changes">{c.changes.join(' · ')}</div>{/if}
            </div>
        {/each}
        {#each work.runs as r (r.id)}
            <RunRow run={r.id} status={r.status}>
                <div class="tk-row-title">{r.name}</div>
                {#if r.chat}<Button size="xs" compact variant="ghost" icon="lucide:message-square" onclick={() => r.chat && void showChat(r.chat)}>{t('Reply')}</Button>{/if}
                <div class="tk-hint" data-tooltip={exact(r.at)}>{r.at ? relative(r.at) : ''}</div>
                {#snippet below()}
                    {#if r.changes.length}<div class="tk-changes">{r.changes.join(' · ')}</div>{/if}
                {/snippet}
            </RunRow>
        {/each}
    </div>
</CollapsibleSection>

<style>

    .tk-rows {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .tk-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-height:  var(--control-compact-height);
    }

    .tk-row-title {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        color:         var(--colour-text-primary);
    }


    .tk-link {
        all:           unset;
        border-radius: var(--radius-sm);
        cursor:        pointer;
    }

    .tk-link:hover { text-decoration: underline; }
    .tk-link:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .tk-work {
        display:        flex;
        flex-direction: column;
    }

    .tk-changes {
        padding-inline-start: calc(var(--space-md) + var(--space-xs));
        color:        var(--colour-text-tertiary);
    }


    .tk-hint {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
    }

</style>
