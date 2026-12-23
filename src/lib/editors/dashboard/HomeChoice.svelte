<!-- Which dashboard Home shows (docs/editors/dashboard/home.md): in Home's own sidebar and in
     Preferences › Interface. Window state, saved with the layout. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Select from '#lib/components/Select.svelte';
    import { dashboards, homeDashboard, loadDashboards, setHome } from './dashboards.svelte.ts';

    interface Props {
        /** Inside a field (a sidebar) rather than with a label above it (Preferences). */
        compact?: boolean;
    }

    let { compact = true }: Props = $props();

    void loadDashboards();

    const NONE = '';

    const options = $derived([
        { value: NONE, label: t('None'), description: tip('Home lists the dashboards to choose from') },
        ...dashboards.list.map((d) => ({ value: d.key, label: d.name, description: d.description || undefined }))
    ]);

</script>

<Select
    {compact}
    label={compact ? t('Home Shows') : undefined}
    aria_label={t('The dashboard Home shows')}
    {options}
    value={homeDashboard() ?? NONE}
    onchange={(o) => o && setHome(o.value || null)}
/>
