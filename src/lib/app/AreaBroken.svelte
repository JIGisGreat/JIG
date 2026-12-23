<!-- In place of an area whose editor threw while it was drawn (a saved document it was showing
     was bad: docs/editors/window/workspaces.md#a-layout-that-cant-be-read), so the rest of the
     window stays usable. Try Again draws it afresh; Home's area can't show another editor, the
     others can. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { isHomeArea, setAreaType, type AreaLeaf } from './layout.svelte.ts';
    import { EDITORS } from './editors.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
        error: unknown;
        reset: () => void;
    }

    let { area, error, reset }: Props = $props();

    const message = $derived(error instanceof Error ? error.message : String(error));

</script>

<div class="ab" role="alert" data-testid="area-broken">
    <Icon icon="lucide:triangle-alert" size="1.5rem" colour="currentColor" />
    <div class="ab-title">{t('{editor} couldn’t be drawn', { editor: EDITORS[area.type]?.label ?? area.type })}</div>
    <div class="ab-hint">{t('Something it shows, such as a saved document, is damaged. The rest of the window is fine.')}</div>
    <code class="ab-error">{message}</code>
    <div class="ab-actions">
        <Button size="sm" variant="outline" icon="lucide:rotate-cw" onclick={reset}>{t('Try Again')}</Button>
        {#if !isHomeArea(area.id)}
            <Button size="sm" variant="outline" icon="lucide:info" onclick={() => { setAreaType(area.id, 'info'); reset(); }}>{t('Show Info Instead')}</Button>
        {/if}
    </div>
</div>

<style>

    .ab {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-xs);
        flex:            1;
        min-height:      0;
        padding:         var(--space-md);
        text-align:      center;
        color:           var(--colour-text-secondary);
        overflow:        auto;
    }

    .ab-title { font-size: var(--font-size-sm); color: var(--colour-text-primary); }
    .ab-hint  { font-size: var(--font-size-xs); }

    .ab-error {
        max-width:   100%;
        font-size:   var(--font-size-xs);
        word-break:  break-word;
        user-select: text;
    }

    .ab-actions { display: flex; gap: var(--space-xs); margin-top: var(--space-xs); }

</style>
