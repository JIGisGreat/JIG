<!-- The view transform in a header (docs/editors/image-viewer.md#colour-management), as Blender's
     Color Management panel has it: a button naming the View, opening Display, View, Exposure and
     Gamma. The settings are the owner's (an area's); each change is given back to it at once, so a
     drag redraws as it goes. For any editor that draws through `gl-picture.ts`. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Popover from '#lib/components/Popover.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { EXPOSURE, GAMMA, VIEWS, type View, type ViewSettings } from './view-transform.ts';

    interface Props {
        settings: ViewSettings;
        onchange: (change: Partial<ViewSettings>) => void;
    }

    let { settings, onchange }: Props = $props();

    const label = (v: View) => (v === 'agx' ? t('AgX') : v === 'raw' ? t('Raw', null, 'view transform') : t('Standard', null, 'view transform'));
    const changed = $derived(settings.exposure !== 0 || settings.gamma !== 1);

</script>

<Popover side="bottom" align="end" width="17rem">
    {#snippet trigger({ open })}
        <Button
            size="xs" compact
            variant={open ? 'solid' : changed ? 'outline' : 'ghost'}
            icon="lucide:aperture"
            aria_label={t('Colour Management: {view}', { view: label(settings.view) })}
            tooltip={tip('Colour Management: how the image’s values are shown')}
        >{label(settings.view)}</Button>
    {/snippet}

    <div class="vt win-chrome">
        <div class="vt-title">{t('Colour Management')}</div>
        <div class="vt-row">
            <div class="vt-label">{t('Display')}</div>
            <div class="vt-value">{t('sRGB')}</div>
        </div>
        <div class="vt-row">
            <div class="vt-label">{t('View', null, 'view transform')}</div>
            <SegmentedControl
                compact
                aria_label={t('View', null, 'view transform')}
                value={settings.view}
                options={VIEWS.map((v) => ({ value: v, label: label(v) }))}
                onchange={(v) => onchange({ view: v as View })}
            />
        </div>
        <NumberField compact label={t('Exposure')} value={settings.exposure} {...EXPOSURE} step={0.1} onchange={(v) => onchange({ exposure: v })} />
        <NumberField compact label={t('Gamma')} value={settings.gamma} {...GAMMA} step={0.1} onchange={(v) => onchange({ gamma: v })} />
    </div>
</Popover>

<style>

    .vt {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-xs);
        color:          var(--colour-text-primary);
    }

    .vt-title { font-weight: var(--font-weight-semibold); }

    .vt-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .vt-label {
        flex:  0 0 4rem;
        color: var(--colour-text-secondary);
    }

    .vt-value { flex: 1; }

</style>
