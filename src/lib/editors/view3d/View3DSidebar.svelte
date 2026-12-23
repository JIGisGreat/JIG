<!-- The 3D Viewer's sidebar (docs/editors/3d-viewer.md#the-sidebar): its Geometry tab, Material
     while a material is shown, what's shown and where it came from, its counts as Geometry Info
     gives them, its size and attributes, and its parts, chosen here as in the view; its View tab,
     Blender's: Focal Length and Clip Start and End. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import type { ModelInfo } from './scene-model.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { view3dSpace, type GeometryInfo, type Shown } from './view3d-space.svelte.ts';
    import { CLIP, LENS } from './view3d-view.ts';

    interface Props {
        area:     AreaLeaf;
        tab:      string;
        shown:    Shown;
        /** A material is shown, on the preview sphere: the tab is worded for it. */
        material: boolean;
        info:     GeometryInfo | null;
        model:    ModelInfo | null;
        onpick:   (part: number, extend: boolean) => void;
        onshow?:  () => void;
    }

    let { area, tab, shown, material, info, model, onpick, onshow }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = view3dSpace(area);

    /** Parts listed at most: a geometry of many thousands of instances lists its first ones. */
    const MAX_PARTS = 200;

    const num = (n: number, digits = 0) => n.toLocaleString(locale(), { maximumFractionDigits: digits });
    const noun = $derived(material ? t('Material') : t('Geometry'));
    const source = $derived(space.follow ? t('Preview') : shown.path ? t('File') : shown.from?.workflow ? t('Run result') : noun);
    const size = $derived(info ? info.max.map((v, i) => num(v - info.min[i], 3)).join(' × ') : '');
    const picked = $derived(new Set(space.selected));
    const parts = $derived(model?.parts ?? []);

    const DOMAINS: Record<string, () => string> = {
        point: () => t('Point'), edge: () => t('Edge'), face: () => t('Face'), corner: () => t('Face Corner'), instance: () => t('Instance')
    };

</script>

{#if tab === 'view'}
    <CollapsibleSection compact title={t('View')} open>
        <div class="vs-fields">
            <NumberField compact label={t('Focal Length')} value={space.lens} min={LENS.min} max={LENS.max} soft_max={250} step={1} precision={0} onchange={(v) => { space.lens = v; }} />
            <NumberField compact label={t('Clip Start')} value={space.clip_start} min={1e-6} max={space.clip_end} step={0.01} precision={3} onchange={(v) => { space.clip_start = v; }} />
            <NumberField compact label={t('Clip End')} value={space.clip_end} min={space.clip_start} step={10} precision={1} onchange={(v) => { space.clip_end = v; }} />
        </div>
        <div class="vs-actions">
            <Button size="xs" compact variant="outline" icon="lucide:rotate-ccw" disabled={space.lens === LENS.default && space.clip_start === CLIP.start && space.clip_end === CLIP.end} onclick={() => Object.assign(space, { lens: LENS.default, clip_start: CLIP.start, clip_end: CLIP.end })}>{t('Reset')}</Button>
        </div>
    </CollapsibleSection>
{:else if !shown.value}
    <div class="esb-empty">{t('Nothing shown.')}</div>
{:else}
    <CollapsibleSection compact title={noun} open>
        <dl class="vs-props">
            {#if shown.from?.name && !space.follow}<div><dt>{t('Name')}</dt><dd translate="no">{shown.from.name}</dd></div>{/if}
            <div><dt>{t('Source')}</dt><dd>{source}</dd></div>
            {#if shown.path}<div><dt>{t('Path')}</dt><dd class="vs-path" translate="no">{shown.path}</dd></div>{/if}
            {#if shown.from?.workflow}<div><dt>{t('Workflow')}</dt><dd translate="no">{shown.from.workflow}</dd></div>{/if}
            {#if shown.from?.output}<div><dt>{t('Output')}</dt><dd translate="no">{shown.from.output}</dd></div>{/if}
            {#if space.follow && shown.from?.node}<div><dt>{t('Node')}</dt><dd class="vs-path" translate="no">{shown.from.node}</dd></div>{/if}
            {#if info}
                <div><dt>{t('Points')}</dt><dd>{num(info.points)}</dd></div>
                <div><dt>{t('Edges')}</dt><dd>{num(info.edges)}</dd></div>
                <div><dt>{t('Faces')}</dt><dd>{num(info.faces)}</dd></div>
                <div><dt>{t('Corners')}</dt><dd>{num(info.corners)}</dd></div>
                <div><dt>{t('Instances')}</dt><dd>{num(info.instances)}</dd></div>
            {/if}
            {#if model}<div><dt>{t('Triangles')}</dt><dd>{num(model.triangles)}</dd></div>{/if}
            {#if info}<div><dt>{t('Dimensions')}</dt><dd>{size}</dd></div>{/if}
        </dl>
        {#if shown.path && onshow}
            <div class="vs-actions">
                <Button size="xs" compact variant="outline" icon="lucide:folder-search" onclick={onshow}>{t('Show in File Browser')}</Button>
            </div>
        {/if}
    </CollapsibleSection>

    {#if info?.attributes.length}
        <CollapsibleSection compact title={t('Attributes')}>
            <dl class="vs-props">
                {#each info.attributes as a (`${a.domain}:${a.name}`)}
                    <div><dt translate="no">{a.name}</dt><dd>{DOMAINS[a.domain]?.() ?? a.domain} · <span translate="no">{a.type}</span></dd></div>
                {/each}
            </dl>
        </CollapsibleSection>
    {/if}

    {#if parts.length}
        <CollapsibleSection compact title={t('Parts')} open>
            <div class="vs-parts" role="listbox" aria-label={t('Parts')} aria-multiselectable="true">
                {#each parts.slice(0, MAX_PARTS) as part, i (i)}
                    <div
                        class="vs-part"
                        class:is-selected={picked.has(i)}
                        class:is-active={space.selected[space.selected.length - 1] === i}
                        role="option"
                        tabindex="-1"
                        aria-selected={picked.has(i)}
                        onclick={(e) => onpick(i, e.shiftKey || e.ctrlKey || e.metaKey)}
                        onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && onpick(i, e.shiftKey)}
                    >
                        <Icon icon="lucide:box" />
                        <div class="vs-part-name" translate="no">{part.name || t('Part {n}', { n: i + 1 })}</div>
                    </div>
                {/each}
                {#if parts.length > MAX_PARTS}
                    <div class="vs-more">{t(['and {n} more', 'and {n} more'], { n: parts.length - MAX_PARTS })}</div>
                {/if}
            </div>
        </CollapsibleSection>
    {/if}
{/if}


<style>

    .vs-props {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        margin:         0;
        padding:        0;
        border:         none;
    }

    .vs-props > div {
        display:               grid;
        grid-template-columns: 5.5rem 1fr;
        gap:                   var(--space-xs);
    }

    .vs-props dt,
    .vs-props dd {
        margin:    0;
        padding:   0;
        border:    none;
        font-size: var(--font-size-xs);
        overflow-wrap: anywhere;
    }

    .vs-props dt { color: var(--colour-text-tertiary); font-weight: normal; }
    .vs-path     { word-break: break-all; }

    .vs-fields {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .vs-actions {
        display:     flex;
        align-items: flex-start;
        margin-top:  var(--space-sm);
    }

    .vs-parts {
        display:        flex;
        flex-direction: column;
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-sm);
    }

    .vs-part {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-3xs) var(--space-xs);
        cursor:      default;
        font-size:   var(--font-size-xs);
    }

    .vs-part:hover       { background: var(--colour-state-hover); }
    .vs-part.is-selected { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .vs-part.is-active   { font-weight: var(--font-weight-semibold); }

    .vs-part-name {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .vs-more {
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
        padding-inline-start: var(--space-xs);
    }

</style>
