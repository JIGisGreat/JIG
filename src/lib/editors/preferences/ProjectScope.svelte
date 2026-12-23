<!-- Preferences' scope switch (docs/library/projects.md#settings), above a page a project can
     override, as VS Code's User and Workspace tabs: All Projects edits Preferences, a project its
     own settings, which its runs use over Preferences'. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Select from '#lib/components/Select.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import { scope } from './environment.svelte.ts';
    import { choose } from './project-scope.svelte.ts';
    import { loadProjects, place } from '#lib/app/project.svelte.ts';

    // The projects are the window's list (`app/project.svelte.ts`).
    onMount(loadProjects);

    // One that's gone: back to All Projects.
    $effect(() => {
        if (scope.project && place.loaded && !place.projects.some((p) => p.key === scope.project)) void choose(null);
    });

    const ALL = '';
    const options = $derived([
        { value: ALL, label: t('All Projects'), icon: 'lucide:globe' },
        ...place.projects.map((p) => ({ value: p.key, label: p.name, icon: 'lucide:folder-kanban' }))
    ]);

</script>

<div class="ps">
    <div class="ps-field">
        <Select
            label={t('Settings For')}
            {options}
            value={scope.project ?? ALL}
            tooltip={tip("All Projects edits Preferences; a project, the settings it uses over Preferences' in its runs.")}
            onchange={(o) => o && void choose(o.value || null)}
        />
    </div>
    {#if scope.project}
        <FieldHint>{t("A project's runs use what it sets here, and Preferences' for the rest. What's the engine's alone is the same in every project, and isn't shown.")}</FieldHint>
    {/if}
</div>

<style>

    .ps {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        margin-bottom:  var(--space-md);
        max-width:      28rem;
    }

</style>
