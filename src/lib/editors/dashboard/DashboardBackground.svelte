<!-- A dashboard's background, in its sidebar's Editor Settings › View: the picture, its Dim and Blur,
     and the effects over it. It's part of the dashboard, so it looks the same wherever it's shown. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import EffectStack from '#lib/app/EffectStack.svelte';
    import PictureFields from '#lib/app/PictureFields.svelte';
    import Button from '#lib/components/Button.svelte';
    import { choosePicture } from '#lib/editors/files/file-dialog.svelte.ts';
    import type { DashboardView } from './dashboard-view.svelte.ts';
    import { setDashboardPicture, updateDashboard, type DashboardInfo } from './dashboards.svelte.ts';

    interface Props {
        dv:    DashboardView;
        shown: DashboardInfo;
    }

    let { dv, shown }: Props = $props();

    function pick_picture(d: DashboardInfo) {
        choosePicture({
            title: t('Background for “{name}”', { name: d.name }),
            action: t('Use Picture'),
            action_icon: 'lucide:image',
            onpick: (path) => void setDashboardPicture(d, path)
        });
    }

</script>

<div class="db-view-head" data-tooltip={tip("Part of the dashboard, so it looks the same wherever it's shown")}>{t('Background')}</div>
<div class="db-picture-row">
    {#if dv.picture}
        <img class="db-thumb" src={dv.picture} alt="" />
    {/if}
    <div class="db-grow">{dv.picture ? t('Picture') : t('Preferences ({effect})', { effect: dv.prefs.picture ? t('Picture') : t('None') })}</div>
    <Button size="xs" compact variant="ghost" icon="lucide:image" tooltip={tip('Choose a picture to show behind the widgets')} onclick={() => pick_picture(shown)}>{dv.picture ? t('Change') : t('Choose')}</Button>
    {#if dv.picture}
        <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Remove the picture')} tooltip={tip('Remove the picture')} onclick={() => void setDashboardPicture(shown, null)} />
    {/if}
</div>
<PictureFields dim={dv.dim} blur={dv.blur} disabled={!dv.picture} oninput={(c) => dv.settle(c, t('Change Background'))} />
<div class="db-view-head" data-tooltip={tip('Drawn over the picture, wherever the dashboard is shown. Preferences › Themes sets them for every dashboard.')}>{t('Effects')}</div>
<EffectStack value={dv.own_layers} under={dv.prefs.layers} inherit={t('Preferences')} what={t('the widgets')} onchange={(layers) => dv.setLayers(layers)} />

<style>

    .db-view-head {
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .db-picture-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .db-thumb {
        width:         2.5rem;
        height:        1.6rem;
        object-fit:    cover;
        border-radius: var(--radius-sm);
    }

    .db-grow { flex: 1; min-width: 0; color: var(--colour-text-secondary); }

</style>
