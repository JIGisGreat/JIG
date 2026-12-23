<!-- The header's toolbar and sidebar buttons, at its right end in that order, every editor's
     alike (docs/editors/window/area-header.md). An editor gives the regions it has: each is shown
     while open, and named and explained as the editor's own (the Tasks editor's Lists). -->
<script lang="ts" module>

    export interface RegionToggle {
        shown:     boolean;
        onclick:   () => void;
        /** Its name, "Toolbar" or "Sidebar" when left out; give `tooltip` with it. */
        label?:    string;
        /** Its tooltip, "Toolbar (T)" or "Sidebar (N)" when left out. */
        tooltip?:  string;
        disabled?: boolean;
    }

</script>

<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        toolbar?: RegionToggle;
        sidebar?: RegionToggle;
    }

    let { toolbar, sidebar }: Props = $props();

</script>

{#if toolbar}
    <Button size="xs" compact variant={toolbar.shown ? 'solid' : 'ghost'} icon="lucide:panel-left" disabled={toolbar.disabled}
        aria_label={toolbar.label ?? t('Toolbar')}
        tooltip={toolbar.tooltip ?? tip('Toolbar ({key})', { key: t('T', null, 'key') })}
        onclick={toolbar.onclick} />
{/if}
{#if sidebar}
    <Button size="xs" compact variant={sidebar.shown ? 'solid' : 'ghost'} icon="lucide:panel-right" disabled={sidebar.disabled}
        aria_label={sidebar.label ?? t('Sidebar')}
        tooltip={sidebar.tooltip ?? tip('Sidebar ({key})', { key: t('N', null, 'key') })}
        onclick={sidebar.onclick} />
{/if}
