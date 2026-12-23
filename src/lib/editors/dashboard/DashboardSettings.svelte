<!-- The Dashboard editor's sidebar Dashboard tab: the dashboard's name and description, its grid,
     a note that it has no theme of its own, only a background, whether it keeps its author's state, its parameters (./DashboardParameters.svelte), whether
     Home shows it, and its asset metadata. A view-only dashboard's (a wall display's) has only its
     parameters' values, which are the area's, not the dashboard's. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { dashboardResource } from '#lib/editors/assets/resources.svelte.ts';
    import { resourceTarget } from '#lib/editors/assets/asset-target.ts';
    import AssetSection from '#lib/editors/assets/AssetSection.svelte';
    import DescribedField from '#lib/editors/assets/DescribedField.svelte';
    import type { DashboardView } from './dashboard-view.svelte.ts';
    import { homeDashboard, setHome, updateDashboard, type DashboardInfo } from './dashboards.svelte.ts';
    import { saveAuthorState, viewerChanged } from './author-state.svelte.ts';
    import HomeChoice from './HomeChoice.svelte';
    import DashboardParameters from './DashboardParameters.svelte';

    interface Props {
        dv:     DashboardView;
        shown:  DashboardInfo;
    }

    let { dv, shown }: Props = $props();

    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>

<div class="db-side">
    {#if dv.view_only}
        <DashboardParameters {dv} {shown} />
    {:else}
        <TextField
            compact
            label={t('Name')}
            value={shown.name}
            onblur={(e) => dv.commitText(shown, 'name', (e.currentTarget as HTMLInputElement).value, t('Rename Dashboard'))}
            onkeydown={(e) => { stop(e); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
        />
        <DescribedField describe={{ key: shown.key, name: shown.name }} onresult={(description) => dv.commitText(shown, 'description', description, t('Change Description'))}>
            <TextArea
                compact
                label={t('Description')}
                rows={3}
                value={shown.description}
                onblur={(e) => dv.commitText(shown, 'description', (e.currentTarget as HTMLTextAreaElement).value, t('Change Description'))}
                onkeydown={stop}
            />
        </DescribedField>
        <NumberField compact integer label={t('Columns')} min={1} max={48} soft_max={24} value={dv.draft.columns ?? shown.columns} onchange={(v) => dv.settleNumber('columns', v, t('Change Grid'))} />
        <NumberField compact integer label={t('Row Height (px)')} min={24} max={400} soft_max={200} step={4} value={dv.draft.row_height ?? shown.row_height} onchange={(v) => dv.settleNumber('row_height', v, t('Change Grid'))} />
        <NumberField compact integer label={t('Spacing (px)')} min={0} max={64} soft_max={32} value={dv.draft.gap ?? shown.gap} onchange={(v) => dv.settleNumber('gap', v, t('Change Grid'))} />
        <div class="db-muted">{t('A dashboard is drawn in the window’s theme: its look of its own is its background, in Editor Settings › View.')}</div>
        <div data-tooltip={tip('What a viewer changes (area widgets’ editors, forms’ values) lasts their session; the next starts from what’s saved. Edit mode’s changes are saved.')}>
            <Switch compact label={t('Keep Author’s State')} checked={shown.keep_author} onchange={(v) => void updateDashboard(shown, { keep_author: v }, v ? t('Keep Author’s State') : t('Keep Viewer’s Changes'))} />
        </div>
        {#if shown.keep_author}
            <Button size="xs" compact variant="ghost" icon="lucide:save" disabled={!viewerChanged(shown)} tooltip={tip('Save what’s shown now as what each session starts from')} onclick={() => void saveAuthorState(shown)}>{t('Save as Author’s State')}</Button>
    {/if}
    <DashboardParameters {dv} {shown} />
    {#if dv.home}
        <HomeChoice />
    {:else if homeDashboard() !== shown.key}
        <Button size="xs" compact variant="ghost" icon="lucide:house" onclick={() => setHome(shown.key)}>{t('Set as Home')}</Button>
    {:else}
        <div class="db-muted">{t('Home shows this dashboard.')}</div>
    {/if}
    <AssetSection target={resourceTarget(dashboardResource(shown))} with_description={false} />
    {/if}
</div>

<style>

    .db-side {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .db-muted { color: var(--colour-text-tertiary); }

</style>
