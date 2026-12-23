<!-- The project selector at the right of the top bar, where Blender has its scene selector
     (docs/library/projects.md#being-in-a-project), one framed group: the browser, the window's
     project's name (No Project outside one), renamed in place, New, which makes one and puts the
     window in it, ×, which leaves it and shows everything, and the pin that keeps it open. Folded,
     as it starts, it's a folder icon among the tray's, opening it in a pop-out. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
    import Popover from '#lib/components/Popover.svelte';
    import { byName } from './browser-entries.ts';
    import { interfacePrefs } from './interface.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { deleteProject, loadProjects, newProject, place, renameProject, setProject, windowProject } from './project.svelte.ts';

    const shown = $derived(windowProject());
    let popped = $state(false);

    /** Kept open in the bar, or folded into its icon. */
    function keep(open: boolean) {
        popped = false;
        interfacePrefs.project_open = open;
    }

    /** The browser: New Project, No Project, then the projects by name. */
    function browse_menu(): BrowserMenu {
        const none: BrowserEntry = {
            id: 'none', label: t('No Project'), icon: 'lucide:globe', checked: !place.project,
            description: tip('Everything, as outside any project'), onclick: () => setProject(null)
        };
        const projects = byName(place.projects.map((p): BrowserEntry => ({
            id: p.key, label: p.name, icon: 'lucide:folder-kanban', checked: p.key === place.project, group: t('Projects'),
            onclick: () => setProject(p.key),
            context: () => [{ id: 'delete', label: t('Delete Project'), icon: 'lucide:trash-2', description: tip('What it has stays.'), onclick: () => void deleteProject(p) }]
        })));
        return {
            create: [{ id: 'new', label: t('New Project'), icon: 'lucide:plus', description: tip('New project, and put this window in it'), onclick: () => void newProject() }],
            recent: [],
            all: [none, ...projects]
        };
    }

</script>

{#snippet selector()}
    <div class="psel-frame">
        <DataBlockSelector
            icon="lucide:folder-kanban"
            noun={t('project')}
            heading={t('Projects')}
            browser={browse_menu}
            onbrowse={() => void loadProjects()}
            name={shown?.name ?? ''}
            placeholder={t('No Project')}
            tooltip={shown ? undefined : tip('Outside any project: everything is shown')}
            onrename={shown ? (name) => void renameProject(shown, name) : undefined}
            onnew={() => void newProject()}
            new_title={tip('New project, and put this window in it')}
            onclose={shown ? () => setProject(null) : undefined}
            close_title={tip('Leave the project, showing everything again')}
            pin={interfacePrefs.project_open
                ? { pinned: true, label: t('Fold Project Selector'), tooltip: tip('Fold the project selector into its icon'), onclick: () => keep(false) }
                : { pinned: false, label: t('Keep Project Selector Open'), tooltip: tip('Keep the project selector open in the top bar'), onclick: () => keep(true) }}
        />
    </div>
{/snippet}

<div class="psel">
    {#if interfacePrefs.project_open}
        {@render selector()}
    {:else}
        <Popover bind:open={popped} align="end" width="auto" label={t('Projects')} nested padding="sm">
            {#snippet trigger({ open })}
                <Button size="xs" compact variant={open ? 'solid' : 'ghost'} icon="lucide:folder-kanban" aria_label={t('Project')}
                    tooltip={shown ? tip('Project: {name}', { name: shown.name }) : tip('No Project: everything is shown')} />
            {/snippet}
            <div class="psel-pop win-chrome">{@render selector()}</div>
        </Popover>
    {/if}
</div>

<style>

    /* Set apart from the tabs by a line, as the menus are; the tray's icons follow. */
    .psel {
        display:      flex;
        flex:         none;
        align-items:  center;
        margin-inline-start:  auto;
        padding-inline-start: var(--space-sm);
        border-inline-start:  var(--border-width-sm) solid var(--colour-border-default);
    }

    /* Its parts framed together, so New reads as the project's, not the editor's. */
    .psel-frame {
        display:          flex;
        padding:          0 var(--space-3xs);
        border:           var(--border-width-sm) solid var(--colour-border-default);
        border-radius:    var(--radius-md);
        background:       var(--control-compact-bg);
        --dbs-name-width: clamp(6rem, 20cqi, 10.5rem);
    }

    /* Portaled, outside the bar it measures. */
    .psel-pop {
        display:          flex;
        font-family:      var(--font-family-body);
    }

    .psel-pop .psel-frame { --dbs-name-width: 12rem; }

</style>
