<!-- The pop-up window (docs/editors/window/editor-types.md#opening-editors): an editor over the
     window, for showing something the workspace has no editor for, when Preferences › Interface
     says so or the user chose it. Done closes it; Move to Area puts the editor in the workspace
     instead. Also the question asked when Open Editors is Ask. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import Area from './Area.svelte';
    import { EDITORS } from './editors.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { interfacePrefs } from './interface.svelte.ts';
    import { activeWorkspace } from './layout.svelte.ts';
    import { asking, closePopup, popup, popupToArea, swapTarget } from './open-editor.svelte.ts';

    let remember = $state(false);

    function answer(how: 'swap' | 'popup' | null) {
        if (how && remember) interfacePrefs.open_editors = how;
        remember = false;
        asking.resolve?.(how);
    }

    const label = $derived(asking.type ? EDITORS[asking.type].label : '');

</script>

<Modal open={popup.open} title={EDITORS[popup.area.type].label} size="xl" onclose={closePopup}>
    {#if popup.open}
        <div class="ep win-chrome">
            <Area area={popup.area} />
        </div>
    {/if}
    {#snippet footer()}
        <div class="ep-foot win-chrome">
            {#if activeWorkspace()?.canvas}
                <Button size="sm" compact variant="ghost" icon="lucide:app-window" tooltip={tip('Show it in a new window on the canvas instead')} onclick={popupToArea}>{t('Move to Window')}</Button>
            {:else}
                <Button size="sm" compact variant="ghost" icon="lucide:panel-top-open" disabled={!swapTarget()} tooltip={swapTarget() ? tip('Show it in an area of the workspace instead, with Back to return') : tip('Home’s area can’t show another editor: open a workspace to move it there')} onclick={popupToArea}>{t('Move to Area')}</Button>
            {/if}
            <Button size="sm" compact variant="solid" onclick={closePopup}>{t('Done')}</Button>
        </div>
    {/snippet}
</Modal>

<Modal open={!!asking.type} title={t('Open the {editor}', { editor: label })} size="md" onclose={() => answer(null)}>
    <div class="ea win-chrome">
        <div>{t('This workspace has no {editor}. Show it here instead?', { editor: label })}</div>
        <Checkbox compact label={t("Don't ask again")} checked={remember} onchange={(v) => (remember = v)} />
        <div class="ea-hint">{t('Preferences › Interface › Open Editors changes this later.')}</div>
    </div>
    {#snippet footer()}
        <div class="ep-foot win-chrome">
            <Button size="sm" compact variant="ghost" onclick={() => answer(null)}>{t('Cancel')}</Button>
            <Button size="sm" compact variant="outline" icon="lucide:app-window" onclick={() => answer('popup')}>{t('Pop-up Window')}</Button>
            <Button size="sm" compact variant="solid" icon="lucide:replace" tooltip={tip('The area you used becomes the {editor}, with Back to return', { editor: label })} onclick={() => answer('swap')}>{t('Swap Area')}</Button>

        </div>
    {/snippet}
</Modal>

<style>

    .ep {
        display:        flex;
        flex-direction: column;
        /* The modal is at most 80% of the window, with its title and buttons. */
        height:         max(20rem, min(calc(80dvh - 11rem), 48rem));
        font-size:      var(--font-size-xs);
        color:          var(--colour-text-primary);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-md);
        overflow:       hidden;
    }

    .ep-foot {
        display:         flex;
        justify-content: flex-end;
        gap:             var(--space-xs);
        width:           100%;
    }

    .ea {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        font-size:      var(--font-size-sm);
    }

    .ea-hint {
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

</style>
