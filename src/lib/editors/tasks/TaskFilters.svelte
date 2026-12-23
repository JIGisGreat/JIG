<!-- The Tasks editor's filter, in its header: tasks by status (the list's, or in All Lists each
     name's; the board shows every status), assignee, due date and tag, said in words on the filter's button. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import FilterButton from '#lib/components/FilterButton.svelte';
    import Select from '#lib/components/Select.svelte';
    import ProjectFilter from '#lib/app/ProjectFilter.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { filtersInHeader } from '#lib/app/interface.svelte.ts';
    import { allTags, type StatusView, type TaskFilter } from './tasks.svelte.ts';

    interface Props {
        area:    AreaLeaf;
        /** The area's filter, changed by `onfilter`. */
        filter:  TaskFilter;
        onfilter: (change: Partial<TaskFilter>) => void;
        /** The statuses of the lists shown. */
        statuses: StatusView[];
        /** The board shows every status. */
        board:   boolean;
        onreset: () => void;
        /** In a project, what's outside it too. */
        all_projects: boolean;
        onprojects:   (all: boolean) => void;
    }

    let { area, filter, onfilter, statuses, board, onreset, all_projects, onprojects }: Props = $props();

    const STATUS_FILTERS: { value: TaskFilter['status']; label: string }[] = $derived([
        { value: 'open', label: t('Open') }, { value: 'any', label: t('Any') }, ...statuses.map((s) => ({ value: s.key, label: s.label }))
    ]);
    const ASSIGNEE_FILTERS: { value: TaskFilter['assignee']; label: string }[] = $derived([
        { value: 'anyone', label: t('Anyone') }, { value: 'user', label: t('You') }, { value: 'agents', label: t('Agents') }, { value: 'nobody', label: t('Nobody') }
    ]);
    const DUE_FILTERS: { value: TaskFilter['due']; label: string }[] = $derived([
        { value: 'any', label: t('Any Time') }, { value: 'overdue', label: t('Overdue') }, { value: 'today', label: t('Today') },
        { value: 'week', label: t('Next 7 Days') }, { value: 'none', label: t('No Date') }
    ]);

    /** The filters that narrow the list, in words: the default (open tasks, anyone, any time) isn't one. */
    const label = $derived.by(() => {
        const f = filter;
        const parts: string[] = [];
        if (!board && f.status !== 'open') parts.push(STATUS_FILTERS.find((x) => x.value === f.status)?.label ?? f.status);
        if (f.assignee !== 'anyone') parts.push(ASSIGNEE_FILTERS.find((x) => x.value === f.assignee)!.label);
        if (f.due !== 'any') parts.push(DUE_FILTERS.find((x) => x.value === f.due)!.label);
        if (f.tag) parts.push(`#${f.tag}`);
        return parts.join(' · ');
    });

    const tag_options = $derived([{ value: '', label: t('Any Tag') }, ...allTags().map((tk) => ({ value: tk, label: `#${tk}` }))]);

</script>

<FilterButton inline={filtersInHeader(area)} active={!!label} {label} {onreset}>
    <Select compact label={t('Status')} options={STATUS_FILTERS} value={filter.status} disabled={board}
        tooltip={board ? tip('The board shows every status') : undefined} onchange={(o) => o && onfilter({ status: o.value as TaskFilter['status'] })} />
    <Select compact label={t('Assignee')} options={ASSIGNEE_FILTERS} value={filter.assignee} onchange={(o) => o && onfilter({ assignee: o.value as TaskFilter['assignee'] })} />
    <Select compact label={t('Due')} options={DUE_FILTERS} value={filter.due} onchange={(o) => o && onfilter({ due: o.value as TaskFilter['due'] })} />
    <Select compact label={t('Tag')} options={tag_options} value={filter.tag} disabled={tag_options.length < 2 && !filter.tag} onchange={(o) => o && onfilter({ tag: o.value })} />
    <ProjectFilter checked={all_projects} onchange={onprojects} />
</FilterButton>
