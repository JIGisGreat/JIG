<!-- The Task editor's Subtasks: each one checked off here or shown in the editor, how many it holds
     and when it's due, and a field that adds one (Enter). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { tick } from 'svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';

    import { childrenOf, createTask, dueText, findList, isOpen, plainStatus, setSection, setStatus, statusOf, taskSpace, type Task } from './tasks.svelte.ts';

    interface Props {
        area: AreaLeaf;
        task: Task;
        /** Show a task in the editor. */
        ongo: (id: string) => void;
    }

    let { area, task: tk, ongo }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = taskSpace(area);

    const list = $derived(findList(tk.list));
    const kids = $derived(list ? childrenOf(list) : new Map<string, Task[]>());
    const subtasks = $derived(kids.get(tk.id) ?? []);
    const done = $derived(subtasks.filter((x) => x.category === 'done').length);

    let adder: HTMLDivElement | undefined = $state();

    async function addSubtask(e: KeyboardEvent) {
        e.stopPropagation();
        const input = e.currentTarget as HTMLInputElement;
        if (e.key === 'Escape') return input.blur();
        if (e.key !== 'Enter') return;
        const title = input.value.trim();
        if (!title) return;
        input.value = '';
        await createTask({ title, list: tk.list, parent: tk.id }, t('New Subtask'));
    }

    /** Add a subtask: the section opens and its field takes the keys. */
    export async function focusAdder() {
        setSection(space, 'subtasks', true);
        await tick();
        adder?.querySelector('input')?.focus();
    }

    const toggle = (open: boolean) => {
        setSection(space, 'subtasks', open);
    };

</script>

<CollapsibleSection title={t('Subtasks')} description={subtasks.length ? tip('{done} of {n} done', { done, n: subtasks.length }) : undefined}
    open={!space.closed.includes('subtasks')} ontoggle={toggle}>
    <div class="tk-rows">
        {#each subtasks as x (x.id)}
            {@const under = kids.get(x.id)?.length ?? 0}
            <div class="tk-row" class:is-finished={!isOpen(x)}>
                <Checkbox compact round checked={x.category === 'done'} aria_label={x.category === 'done' ? t('Open it again') : t('Mark it done')} onchange={(v) => void setStatus(x, v ? 'done' : 'open')} />
                {#if !plainStatus(x) && statusOf(x)}
                    {@const s = statusOf(x)!}
                    <div class="tk-icon" role="img" aria-label={s.label} data-tooltip={s.label}><Icon icon={s.icon} size="0.85rem" colour={s.colour} /></div>
                {/if}
                <button type="button" class="tk-link tk-row-title" data-tooltip={tip('Show it here')} onclick={() => ongo(x.id)}>{x.title}</button>
                {#if under}<div class="tk-hint">{t(['{n} subtask', '{n} subtasks'], { n: under })}</div>{/if}
                {#if x.due}<div class="tk-hint">{dueText(x.due)}</div>{/if}
            </div>
        {/each}
    </div>
    <div class="tk-add" bind:this={adder}>
        <TextField compact aria_label={t('Add a subtask')} placeholder={t('Add a subtask ({key})', { key: t('Enter', null, 'key') })} onkeydown={addSubtask} />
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

    .tk-row.is-finished .tk-row-title { color: var(--colour-text-tertiary); text-decoration: line-through; }

    .tk-row-title {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        color:         var(--colour-text-primary);
    }

    .tk-icon { display: flex; }

    .tk-link {
        all:           unset;
        border-radius: var(--radius-sm);
        cursor:        pointer;
    }

    .tk-link:hover { text-decoration: underline; }
    .tk-link:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .tk-add { margin-top: var(--space-xs); }

    .tk-hint {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
    }

</style>
