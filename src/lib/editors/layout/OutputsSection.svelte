<!-- The Layout tab's Outputs and Events
     (docs/editors/layout-editor/interface-and-bindings.md#its-interface): what the widget gives
     where it's placed, beside its parameters. An output is typed and bound to what gives it, as a
     property is; an event is a control's event or a data source's run finishing. A dashboard wires
     them to its other placements. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { socketType, typeLabel } from '#lib/graph/registry.svelte.ts';
    import BindingField from './BindingField.svelte';
    import { describe } from './components.ts';
    import {
        addEvent, addOutput, removeEvent, removeOutput, updateEvent, updateOutput, type LayoutEvent, type LayoutInfo
    } from './layouts.svelte.ts';

    interface Props {
        widget: LayoutInfo;
        /** The socket types it can give, as a parameter's. */
        types:  { value: string; label: string }[];
    }

    let { widget, types }: Props = $props();

    let open = $state<Record<string, boolean>>({});

    const outputs = $derived(widget.outputs ?? []);
    const events = $derived(widget.events ?? []);

    // What an event can be: each control's events, then each data source's finishing.
    const HAPPENS = $derived([
        ...widget.components.flatMap((c) => {
            const d = describe(c.type);
            const named = c.props.label?.kind === 'static' ? String(c.props.label.value ?? '') : '';
            return (d.events ?? []).map((ev) => ({ value: `c/${c.id}/${ev.id}`, label: `${named || d.label} › ${ev.name}` }));
        }),
        ...widget.sources.map((s) => ({ value: `s/${s.id}`, label: t('{source} › Finished', { source: s.name }) }))
    ]);

    const happens = (e: LayoutEvent): string => (e.component ? `c/${e.component}/${e.event}` : e.source ? `s/${e.source}` : '');

    function choose(e: LayoutEvent, value: string) {
        const [k, id, ev] = value.split('/');
        const next = k === 'c' ? { component: id!, event: ev!, source: null } : { component: null, event: null, source: id! };
        if (value !== happens(e)) void updateEvent(widget, e.id, next, t('Change Event'));
    }

    const stop = (e: KeyboardEvent) => e.stopPropagation();
    const blurOnEnter = (e: KeyboardEvent) => {
        stop(e);
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

    /** A name or description typed: saved once it's left, if it changed. */
    function typed(input: EventTarget | null, was: string, save: (v: string) => unknown, required = false) {
        const v = (input as HTMLInputElement).value.trim();
        if (v !== was && (v || !required)) save(v);
    }

</script>

<div class="wp-section">{t('Outputs')}</div>
<div class="wp-muted">{t('Values it gives where it’s placed: what a control holds, a data source’s output. A dashboard can wire them to its other placements.')}</div>
{#each outputs as o (o.id)}
    <CollapsibleSection compact title={t('{name} ({type})', { name: o.name, type: typeLabel(socketType(o.type)) })} open={open[o.id] ?? false} ontoggle={(v) => (open[o.id] = v)}>
        <div class="wp-item">
            {#key o.name}
                <TextField compact label={t('Name')} value={o.name} onblur={(e) => typed(e.currentTarget, o.name, (name) => updateOutput(widget, o.id, { name }, t('Rename Output')), true)} onkeydown={blurOnEnter} />
            {/key}
            <Select compact label={t('Type')} options={types} value={o.type} onchange={(c) => c && c.value !== o.type && void updateOutput(widget, o.id, { type: c.value }, t('Change Output Type'))} />
            {#key o.type}
                <BindingField
                    {widget}
                    id={o.id}
                    label={t('Gives')}
                    type={o.type}
                    binding={o.value ?? undefined}
                    default={socketType(o.type).default}
                    onchange={(b) => updateOutput(widget, o.id, { value: b ?? null }, t('Change Output'))}
                />
            {/key}
            {#key o.description}
                <TextField compact label={t('Description')} value={o.description} onblur={(e) => typed(e.currentTarget, o.description, (description) => updateOutput(widget, o.id, { description }, t('Change Description')))} onkeydown={blurOnEnter} />
            {/key}
            <div class="wp-actions">
                <Button size="xs" compact variant="ghost" icon="lucide:trash-2" onclick={() => void removeOutput(widget, o.id)}>{t('Remove')}</Button>
            </div>
        </div>
    </CollapsibleSection>
{/each}
<div>
    <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => void addOutput(widget)}>{t('Add Output')}</Button>
</div>

<div class="wp-section">{t('Events')}</div>
<div class="wp-muted">{t('That something happened in it: a button pressed, a data source’s run finished. A dashboard can wire them to run its other placements.')}</div>
{#each events as e (e.id)}
    <CollapsibleSection compact title={e.name} open={open[e.id] ?? false} ontoggle={(v) => (open[e.id] = v)}>
        <div class="wp-item">
            {#key e.name}
                <TextField compact label={t('Name')} value={e.name} onblur={(ev) => typed(ev.currentTarget, e.name, (name) => updateEvent(widget, e.id, { name }, t('Rename Event')), true)} onkeydown={blurOnEnter} />
            {/key}
            <Select
                compact
                label={t('When')}
                options={HAPPENS}
                value={happens(e)}
                placeholder={HAPPENS.length ? t('Choose…') : t('No control has events, and there’s no data source')}
                onchange={(c) => c && choose(e, c.value)}
            />
            {#key e.description}
                <TextField compact label={t('Description')} value={e.description} onblur={(ev) => typed(ev.currentTarget, e.description, (description) => updateEvent(widget, e.id, { description }, t('Change Description')))} onkeydown={blurOnEnter} />
            {/key}
            <div class="wp-actions">
                <Button size="xs" compact variant="ghost" icon="lucide:trash-2" onclick={() => void removeEvent(widget, e.id)}>{t('Remove')}</Button>
            </div>
        </div>
    </CollapsibleSection>
{/each}
<div>
    <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => void addEvent(widget)}>{t('Add Event')}</Button>
</div>

<style>

    .wp-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .wp-muted { color: var(--colour-text-tertiary); }

    .wp-item {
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
