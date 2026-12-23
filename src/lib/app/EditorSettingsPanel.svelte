<!-- The Editor Settings tab of every sidebar
     (docs/editors/window/toolbar-and-sidebar.md#editor-settings): the editor's own settings for
     this area, then View at the bottom, with the editor's view options, the area's background
     (unless the editor's background is part of what it shows, as a dashboard's is) and how its
     toolbar and sidebar sit. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import { asBackground, backgroundFor, type Background } from './appearance.svelte.ts';
    import BackgroundFields from './BackgroundFields.svelte';
    import { EDITORS, type ViewValues } from './editors.ts';
    import { asView, REGION_OPTIONS, regionsForType, viewForType, type Regions } from './interface.svelte.ts';
    import { editorSettings, type AreaLeaf } from './layout.svelte.ts';
    import ViewFields from './ViewFields.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area:        AreaLeaf;
        settings?:   Snippet;
        /** More of View, under the view options (a dashboard's background). */
        view?:       Snippet;
        /** Offer the area's Background; off where the editor draws its own. */
        background?: boolean;
    }

    let { area, settings, view, background = true }: Props = $props();

    const own = $derived(asBackground(area.settings?.[area.type]?.background));

    function set(next: Background) {
        const s = editorSettings(area);
        if (Object.keys(next).length) s.background = next;
        else delete s.background;
    }

    function set_view(next: Partial<ViewValues>) {
        const s = editorSettings(area);
        if (Object.keys(next).length) s.view = next;
        else delete s.view;
    }

    function set_regions(next: Partial<Regions>) {
        const s = editorSettings(area);
        if (Object.keys(next).length) s.regions = next;
        else delete s.regions;
    }

</script>

<div class="esp">
    {#if settings}
        {@render settings()}
    {/if}
    <CollapsibleSection compact title={t('View')} open>
        <div class="esp-section">
            {#if EDITORS[area.type].view}
                <ViewFields
                    options={EDITORS[area.type].view!}
                    value={asView(area.type, area.settings?.[area.type]?.view)}
                    under={viewForType(area.type)}
                    inherit={t('Preferences')}
                    onchange={set_view}
                />
            {/if}
            {@render view?.()}
            {#if background}
                <div class="esp-head" data-tooltip={tip('Preferences › Themes sets it for every editor, and for each kind')}>{t('Background')}</div>
                <BackgroundFields
                    value={own}
                    under={backgroundFor(area.type)}
                    inherit={t('Preferences')}
                    what={t('this {editor}', { editor: EDITORS[area.type].label })}
                    onchange={set}
                />
            {/if}
            <div class="esp-head" data-tooltip={tip('Preferences › Interface sets them for every editor, and for each kind')}>{t('Toolbar and Sidebar')}</div>
            <ViewFields
                options={REGION_OPTIONS}
                value={area.settings?.[area.type]?.regions ?? {}}
                under={{ ...regionsForType(area.type) }}
                inherit={t('Preferences')}
                onchange={set_regions}
            />
        </div>
    </CollapsibleSection>
</div>

<style>

    .esp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .esp-head {
        margin-top:  var(--space-xs);
        font-size:   var(--control-compact-font-size);
        color:       var(--colour-text-secondary);
    }

    .esp-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

</style>
