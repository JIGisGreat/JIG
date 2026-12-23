<!-- The project something that starts runs runs them in (docs/library/projects.md#runs-carry-their-project):
     an automation's, a chat's turns', a widget's data sources'. Kept apart from the projects it's
     listed in, so something in two projects still runs in one. -->
<script lang="ts">

    import Select from '#lib/components/Select.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { place } from './project.svelte.ts';

    interface Props {
        /** A project's key, or null for none. */
        value:    string | null | undefined;
        onchange: (project: string | null) => void;
    }

    let { value, onchange }: Props = $props();

    const NONE = '';
    const options = $derived([
        { value: NONE, label: t('No Project'), icon: 'lucide:globe' },
        ...place.projects.map((p) => ({ value: p.key, label: p.name, icon: 'lucide:folder-kanban' })),
        // One that's gone still shows what it names until it's changed.
        ...(value && !place.projects.some((p) => p.key === value) ? [{ value, label: t('Missing Project'), icon: 'lucide:circle-alert' }] : [])
    ]);

</script>

<Select
    compact
    label={t('Runs In')}
    {options}
    value={value ?? NONE}
    tooltip={tip("The project its runs run in: its settings, and what they make joins it")}
    onchange={(o) => o && (o.value || null) !== (value ?? null) && onchange(o.value || null)}
/>
