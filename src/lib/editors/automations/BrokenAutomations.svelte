<!-- The automations whose files couldn't be read, each in red with why, under the list: the
     table's on a desktop and the phone's list alike (docs/editors/automations.md). -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { errorText } from '#lib/app/errors.ts';
    import { automations } from './automations.svelte.ts';

</script>

{#each automations.broken as b (b.id)}
    <div class="ab">{t("Couldn't read the automation “{name}”: {error}", { name: b.id, error: errorText(b) })}</div>
{/each}

<style>

    .ab {
        margin:        var(--space-xs) var(--space-sm);
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-error) 12%, transparent);
        font-size:     var(--font-size-xs);
        overflow-wrap: anywhere;
    }

</style>
