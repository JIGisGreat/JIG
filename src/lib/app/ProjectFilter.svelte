<!-- A list's All Projects, inside its filters while the window is in a project: on, the list
     shows what's outside the project too, as the Outliner's Blender File view shows everything in
     the file (docs/library/projects.md#being-in-a-project). -->
<script lang="ts">

    import Switch from '#lib/components/Switch.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { place } from './project.svelte.ts';

    interface Props {
        checked:  boolean;
        onchange: (checked: boolean) => void;
    }

    let { checked, onchange }: Props = $props();

</script>

{#if place.project}
    <div class="pf" data-tooltip={tip("What's outside this window's project too")}>
        <Switch compact label={t('All Projects')} {checked} {onchange} />
    </div>
{/if}

<style>

    .pf { display: contents; }

</style>
