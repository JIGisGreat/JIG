<!-- A sidebar's Asset section (docs/library/assets.md#assets), the same in every sidebar that
     shows something that can be an asset: what being one would offer and Mark as Asset, or the
     metadata and Clear Asset. Built from an `AssetTarget` (`asset-target.ts`), as the menus'
     items are. `children` adds notes under it (the node editor's about saving). On a wall display
     it's read only, with no Mark or Clear
     (docs/editors/dashboard/wall-display.md#editors-on-a-wall). -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import AssetFields from './AssetFields.svelte';
    import AssetPreview from './AssetPreview.svelte';
    import { ALWAYS, DESCRIBED, OFFERED, assetItems, type AssetTarget } from './asset-target.ts';

    interface Props {
        target:            AssetTarget;
        /** Show the catalogue (the Resource Manager shows it above, for every resource). */
        with_catalogue?:     boolean;
        /** Show Description (where the editor's own form has it). */
        with_description?: boolean;
        children?:         Snippet;
    }

    let { target, with_catalogue = true, with_description = true, children }: Props = $props();

    const always   = $derived(ALWAYS[target.kind]);
    const wall     = onWall();
    const readonly = $derived(!!target.readonly || wall);
    // The menus' item, for the button's tooltip, so both say the same.
    const item   = $derived(assetItems(target)[0]);

</script>

<div class="asx" role="group" aria-label={t('Asset')}>
    <div class="asx-head">{t('Asset')}</div>
    {#if always}
        <div class="asx-muted">{always}</div>
    {:else if !target.asset}
        <div class="asx-muted">{OFFERED[target.kind]}</div>
        {#if !wall}<div class="asx-actions">
            <Button size="sm" compact icon="lucide:bookmark-plus" disabled={readonly} tooltip={item?.description} onclick={target.mark}>{t('Mark as Asset')}</Button>
        </div>{/if}
    {/if}
    {#if target.asset}
        <AssetPreview
            preview={target.meta.preview}
            name={target.name ?? ''}
            icon={target.icon}
            library={target.library}
            readonly={readonly}
            generate={target.generate}
            generate_tip={target.drawn}
            onchange={(preview) => target.change({ preview })}
        />
        <AssetFields
            window_undo
            meta={target.meta}
            readonly={readonly}
            {with_catalogue}
            {with_description}
            description_hint={DESCRIBED[target.kind]}
            describe={target.describe}
            onchange={target.change}
        />
        {#if !always && !wall}
            <div class="asx-actions">
                <Button size="sm" compact variant="ghost" icon="lucide:bookmark-x" disabled={readonly} tooltip={item?.description} onclick={target.clear}>{t('Clear Asset')}</Button>
            </div>
        {/if}
    {/if}
    {@render children?.()}
</div>

<style>

    .asx {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .asx-head {
        padding-bottom: var(--space-2xs);
        border-bottom:  var(--border-width-sm) solid var(--colour-border-default);
        color:          var(--colour-text-secondary);
        font-weight:    var(--font-weight-semibold);
    }

    .asx-muted { color: var(--colour-text-tertiary); }

    .asx-actions { display: flex; justify-content: flex-end; gap: var(--space-2xs); }

</style>
