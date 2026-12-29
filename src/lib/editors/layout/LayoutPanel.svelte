<!-- The sidebar's Layout tab (docs/editors/layout-editor/the-editor.md): the layout's name,
     description and size on a dashboard (Height Fit or rows), or another type's page size
     (./PageSizeSection.svelte), its theme (./ThemeSection.svelte) and a Layout's page shown
     (./PageSection.svelte), its Background and Padding (./layout.ts), its interface (parameters, typed like a group's inputs,
     each set where the widget is placed, and its outputs and events, ./OutputsSection.svelte), and whether it's an asset. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { holdEdit } from '#lib/app/drafts.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { socketType, typeLabel } from '#lib/graph/registry.svelte.ts';
    import AssetSection from '#lib/editors/assets/AssetSection.svelte';
    import DescribedField from '#lib/editors/assets/DescribedField.svelte';
    import { resourceTarget } from '#lib/editors/assets/asset-target.ts';
    import { layoutResource } from '#lib/editors/assets/resources.svelte.ts';
    import BindingField from './BindingField.svelte';
    import OutputsSection from './OutputsSection.svelte';
    import GivenSection from './GivenSection.svelte';
    import ListFieldsSection from './ListFieldsSection.svelte';
    import { renameItemField } from './field-rename.svelte.ts';
    import { renameParameter } from './parameter-rename.svelte.ts';
    import PageSection from './PageSection.svelte';
    import PageTemplateSection from './PageTemplateSection.svelte';
    import TemplateParentSection from './TemplateParentSection.svelte';
    import PageSizeSection from './PageSizeSection.svelte';
    import ThemeSection from './ThemeSection.svelte';
    import { givenSentence } from '#lib/editors/sites/site-words.ts';
    import { shows, surfaceOf } from './layout.ts';
    import {
        addParameter, isWidget, removeParameter, updateParameter, updateLayout, type Binding, type LayoutInfo, type LayoutParameter
    } from './layouts.svelte.ts';

    interface Props {
        widget: LayoutInfo;
    }

    let { widget }: Props = $props();

    // The types a parameter can have: the basic socket types, which every widget can show.
    const TYPES = $derived(['string', 'int', 'float', 'bool', 'colour', 'list', 'json'].map((id) => ({ value: id, label: typeLabel(socketType(id)) })));

    // Fit: the rows it needs where it's placed; Rows: as many as it says.
    const HEIGHTS = $derived([{ value: 'fit', label: t('Fit') }, { value: 'rows', label: t('Rows') }]);

    /** What its parameters are given, and where: by type. */
    function params_help(): string {
        const bind = t('Bind properties and data source inputs to them with Parameter.');
        if (isWidget(widget)) return `${t('Set for each placement on a dashboard or a page: a weather widget’s City.')} ${bind}`;
        if (widget.type === 'web_template') return `${givenSentence()} ${bind}`;
        if (widget.type === 'page') return `${t('Given when it’s published, by name: the site’s Latest, Related and All Tags.')} ${bind}`;
        return `${t('Given when it’s rendered, by Render Layout’s Parameters.')} ${bind}`;
    }

    const stop = (e: KeyboardEvent) => e.stopPropagation();
    const blurOnEnter = (e: KeyboardEvent) => {
        stop(e);
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

    function commit(k: 'name' | 'description', value: string, name: string) {
        if (value.trim() !== (widget[k] ?? '').trim()) void updateLayout(widget, { [k]: value.trim() }, name);
    }

    // Dragged numbers change on every move: save once they settle.
    let size = $state<{ w?: number; h?: number }>({});
    let timer: ReturnType<typeof setTimeout> | undefined;
    let release: (() => void) | undefined;
    /** Applied once they settle, or at once when the layout is saved or left (flushEdits). */
    function apply_size() {
        clearTimeout(timer);
        release?.();
        release = undefined;
        const now = size;
        size = {};
        if ((now.w ?? widget.w) !== widget.w || (now.h ?? widget.h) !== widget.h) void updateLayout(widget, now, t('Change Size'));
    }
    function set_size(k: 'w' | 'h', v: number) {
        size = { ...size, [k]: Math.max(1, Math.min(48, Math.round(v))) };
        clearTimeout(timer);
        timer = setTimeout(apply_size, 500);
        release ??= holdEdit(widget.key, apply_size);
    }

    let open = $state<Record<string, boolean>>({});

    const surface = $derived(widget.surface ?? {});
    const own = $derived(surfaceOf(isWidget(widget)));

    function set_surface(id: string, b: Binding | undefined, name: string) {
        const next: Record<string, Binding> = { ...$state.snapshot(surface) } as Record<string, Binding>;
        if (b) next[id] = b;
        else delete next[id];
        void updateLayout(widget, { surface: next }, t('Change {property}', { property: name }));
    }

    function rename(p: LayoutParameter, input: HTMLInputElement) {
        const v = input.value.trim();
        // Cancelled, the field shows the name it has again.
        if (v && v !== p.name) void renameParameter(widget, p, v).then((done) => { if (!done) input.value = p.name; });
    }

</script>

<div class="wp">
    {#key widget.id}
        <TextField compact label={t('Name')} value={widget.name} onblur={(e) => commit('name', (e.currentTarget as HTMLInputElement).value, t('Rename Layout'))} onkeydown={blurOnEnter} />
        <DescribedField describe={{ key: widget.key, name: widget.name, draft: () => $state.snapshot({ name: widget.name, parameters: widget.parameters, sources: widget.sources, components: widget.components }) }} onresult={(description) => commit('description', description, t('Change Description'))}>
            <TextArea
                compact
                label={t('Description')}
                rows={3}
                value={widget.description}
                onblur={(e) => commit('description', (e.currentTarget as HTMLTextAreaElement).value, t('Change Description'))}
                onkeydown={stop}
            />
        </DescribedField>
    {/key}
    {#if widget.type === 'web_template'}
        <div class="wp-section">{t('Page Size')}</div>
        <div class="wp-muted">{t('None: a web template flows at the reader’s width, as a site’s pages do.')}</div>
        <ThemeSection {widget} />
        <TemplateParentSection {widget} />
        <GivenSection {widget} />
    {:else if !isWidget(widget)}
        <PageSizeSection {widget} />
        <ThemeSection {widget} />
        {#if widget.type === 'page'}
            <PageTemplateSection {widget} />
        {/if}
        {#if widget.onPage}
            <PageSection {widget} />
        {/if}
    {:else}
        <div class="wp-section">{t('Size')}</div>
        <div class="wp-muted">{t('In the cells of the dashboard it’s placed on: its columns across and its rows down. Fit gives it the rows it needs at its width. It can be resized where it’s placed.')}</div>
        <div class="wp-size">
            <NumberField compact integer label={t('Width')} min={1} max={48} soft_max={12} value={size.w ?? widget.w} onchange={(v) => set_size('w', v)} />
            <Select compact label={t('Height')} options={HEIGHTS} value={widget.fit ? 'fit' : 'rows'} onchange={(o) => o && (o.value === 'fit') !== widget.fit && void updateLayout(widget, { fit: o.value === 'fit' }, t('Change Height'))} />
        </div>
        {#if !widget.fit}
            <NumberField compact integer label={t('Rows')} min={1} max={48} soft_max={12} value={size.h ?? widget.h} onchange={(v) => set_size('h', v)} />
        {/if}
    {/if}

    <div class="wp-section">{t('Layout')}</div>
    {#each own.filter((p) => shows(p, surface, own)) as p (p.id)}
        <BindingField
            {widget}
            kinds={['static', 'param']}
            id={p.id}
            label={p.name}
            type={p.type}
            binding={surface[p.id]}
            default={p.default}
            options={p.options}
            min={p.min}
            max={p.max}
            subtype={p.subtype}
            picture={p.picture}
            edit={p.edit}
            description={p.description}
            onchange={(b) => set_surface(p.id, b, p.name)}
        />
    {/each}

    <div class="wp-section">{t('Parameters')}</div>
    <div class="wp-muted">{params_help()}</div>
    {#each widget.parameters as p (p.id)}
        <CollapsibleSection compact title={t('{name} ({type})', { name: p.name, type: typeLabel(socketType(p.type)) })} open={open[p.id] ?? false} ontoggle={(o) => (open[p.id] = o)}>
            <div class="wp-param">
                {#key p.name}
                    <TextField compact label={t('Name')} value={p.name} onblur={(e) => rename(p, e.currentTarget as HTMLInputElement)} onkeydown={blurOnEnter} />
                {/key}
                <Select compact label={t('Type')} options={TYPES} value={p.type} onchange={(o) => o && o.value !== p.type && void updateParameter(widget, p.id, { type: o.value, default: socketType(o.value).default ?? null }, t('Change Parameter Type'))} />
                {#if p.type === 'list'}
                    <ListFieldsSection param={p} onchange={(change, name) => void updateParameter(widget, p.id, change, name)} onrename={(from, to) => void renameItemField(widget, p, from, to)} />
                {/if}
                {#key p.type}
                    <BindingField
                        {widget}
                        fixed
                        id={p.id}
                        label={t('Default')}
                        type={p.type}
                        fields={p.fields}
                        binding={{ kind: 'static', value: p.default }}
                        default={socketType(p.type).default}
                        onchange={(b) => b?.kind === 'static' && void updateParameter(widget, p.id, { default: b.value }, t('Change Default'))}
                    />
                {/key}
                {#key p.description}
                    <TextField
                        compact
                        label={t('Description')}
                        value={p.description}
                        onblur={(e) => { const v = (e.currentTarget as HTMLInputElement).value.trim(); if (v !== p.description) void updateParameter(widget, p.id, { description: v }, t('Change Description')); }}
                        onkeydown={blurOnEnter}
                    />
                {/key}
                <div class="wp-actions">
                    <Button size="xs" compact variant="ghost" icon="lucide:trash-2" onclick={() => void removeParameter(widget, p.id)}>{t('Remove')}</Button>
                </div>
            </div>
        </CollapsibleSection>
    {/each}
    <div>
        <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => void addParameter(widget)}>{t('Add Parameter')}</Button>
    </div>
    <OutputsSection {widget} types={TYPES} />

    {#key widget.id}
        <AssetSection target={resourceTarget(layoutResource(widget))} with_description={false} />
    {/key}
</div>

<style>

    .wp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .wp-size {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap:     var(--space-2xs);
    }

    .wp-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .wp-muted { color: var(--colour-text-tertiary); }

    .wp-param {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding-bottom: var(--space-xs);
    }

    .wp-actions {
        display:         flex;
        justify-content: flex-end;
    }

</style>
