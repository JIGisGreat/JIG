<!-- In place of an editor that changes the setup, on a wall display
     (docs/editors/dashboard/wall-display.md#editors-on-a-wall): a shared screen uses the dashboard,
     so a Terminal, Preferences or the Resource Manager isn't drawn there at all, and with it none
     of its menus or keys. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import { EDITORS } from '../editors.ts';
    import type { EditorType } from '../layout.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        type: EditorType;
    }

    let { type }: Props = $props();

    const info = $derived(EDITORS[type]);

</script>

<div class="wn" role="note">
    <Icon icon={info?.icon ?? 'lucide:monitor'} size="1.5rem" colour="currentColor" />
    <div class="wn-title">{t('{editor} can’t be used on a wall display', { editor: info?.label ?? type })}</div>
    <div class="wn-hint">{t('It changes the setup. Open the dashboard in the window to use it.')}</div>
</div>

<style>

    .wn {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-xs);
        flex:            1;
        padding:         var(--space-md);
        text-align:      center;
        color:           var(--colour-text-secondary);
    }

    .wn-title {
        font-size: var(--font-size-sm);
        color:     var(--colour-text-primary);
    }

    .wn-hint { font-size: var(--font-size-xs); }

</style>
