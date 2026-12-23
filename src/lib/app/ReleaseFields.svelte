<!-- An author's Version and Package Id (docs/library/sharing/versions.md), in Export
     Workflow's and Share Assets' dialogs: a version makes a later one an update of it; the id,
     empty, is the package's name made plain by the engine, which checks both as it exports. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import TextField from '#lib/components/TextField.svelte';

    interface Props {
        version:    string;
        package_id: string;
    }

    let { version = $bindable(), package_id = $bindable() }: Props = $props();

    const keep = (e: KeyboardEvent) => e.stopPropagation();

</script>

<TextField compact label={t('Version')} placeholder={t('None')} helper={tip('As semantic versioning writes them (1.2.0): whoever imported an earlier version is offered Update. Empty, it has none.')} bind:value={version} onkeydown={keep} />
{#if version.trim()}
    <TextField compact label={t('Package Id')} placeholder={t('From its name')} helper={tip('What says a later version is the same package (ada.tools): empty, its name made plain.')} bind:value={package_id} onkeydown={keep} />
{/if}
