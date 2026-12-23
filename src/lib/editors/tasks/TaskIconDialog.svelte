<!-- A task list's or a task's Icon dialog (docs/editors/tasks.md): its icon and the icon's colour
     (IconDialog). A list's from its right-click and the List menu; a task's from its right-click,
     and from the sidebar's Icon field, which takes the same suggestions. -->
<script lang="ts" module>

    /** Icons for what a list or a task is for. */
    export const TASK_ICONS = [
        'lucide:list', 'lucide:list-checks', 'lucide:inbox', 'lucide:house', 'lucide:briefcase', 'lucide:shopping-cart',
        'lucide:book-open', 'lucide:graduation-cap', 'lucide:code', 'lucide:bug', 'lucide:rocket', 'lucide:lightbulb',
        'lucide:heart', 'lucide:star', 'lucide:flag', 'lucide:calendar', 'lucide:wrench', 'lucide:plane',
        'lucide:dumbbell', 'lucide:wallet', 'lucide:bot', 'lucide:message-square', 'lucide:image', 'lucide:music'
    ];

</script>

<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import IconDialog from '#lib/app/IconDialog.svelte';
    import { findList, findTask, listIcon, setTaskIcon } from './tasks.svelte.ts';
    import { setListIcon } from './task-lists.svelte.ts';

    interface Props {
        /** Whose icon is being chosen: a list's or a task's, by id. */
        kind:    'list' | 'task';
        id:      string;
        onclose: () => void;
    }

    let { kind, id, onclose }: Props = $props();

    const list = $derived(kind === 'list' ? findList(id) : undefined);
    const task = $derived(kind === 'task' ? findTask(id) : undefined);

</script>

{#if list}
    <IconDialog
        title={t('Icon for “{name}”', { name: list.name })}
        icon={list.icon ?? ''}
        colour={list.icon_colour ?? ''}
        icons={TASK_ICONS}
        placeholder={listIcon({ ...list, icon: null })}
        none={t('Default Icon')}
        none_tip={tip('Show the list’s usual icon')}
        onchange={(icon, colour) => void setListIcon(id, icon, colour)}
        {onclose}
    />
{:else if task}
    <IconDialog
        title={t('Icon for “{name}”', { name: task.title })}
        icon={task.icon ?? ''}
        colour={task.icon_colour ?? ''}
        icons={TASK_ICONS}
        none={t('No Icon')}
        onchange={(icon, colour) => void setTaskIcon(id, icon, colour)}
        {onclose}
    />
{/if}
