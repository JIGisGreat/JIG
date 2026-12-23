<!-- One binding (docs/editors/layout-editor/interface-and-bindings.md#bindings): where a
     component's property or a data source's input gets its value. The button on the left picks the
     kind: a value typed here (with the same widget as a socket of its type), one of the widget's
     parameters, an output of a data source's last run, a data source's menu input's options (known
     before it runs), or a control's value, and for a yes or no from a control that holds something
     else (a Choice), which value makes it yes; inside a Repeat, a field of the item it's drawn for.
     Typing settles before it's saved, as one change; a pick (a dropdown's option, a switch, a
     colour from the list) is saved at once, a step of its own. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import IconPicker from '#lib/components/IconPicker.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import { holdEdit } from '#lib/app/drafts.svelte.ts';
    import { interfaceInput, nodeDef } from '#lib/graph/registry.svelte.ts';
    import type { WidgetHints } from '#lib/graph/types.ts';
    import TextField from '#lib/components/TextField.svelte';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import ListWidget from '#lib/graph/widgets/ListWidget.svelte';
    import type { ListItemField } from '#lib/graph/list-items.ts';
    import ChartField from './ChartField.svelte';
    import ColourField from './ColourField.svelte';
    import EffectsField from './EffectsField.svelte';
    import LinkField from './LinkField.svelte';
    import LinksField from './LinksField.svelte';
    import { describe, type Choice, type PropDesc } from './components.ts';
    import { optionItems } from './display-items.ts';
    import { listOf } from './values.ts';
    import { sourceTarget } from './source-targets.svelte.ts';
    import type { Binding, BindingKind, LayoutInfo } from './layouts.svelte.ts';

    interface Props {
        widget:       LayoutInfo;
        id:           string;
        label:        string;
        /** A socket type id. */
        type:         string;
        binding:      Binding | undefined;
        default?:     unknown;
        options?:     Choice[];
        multiline?:   boolean;
        min?:         number;
        max?:         number;
        subtype?:     PropDesc['subtype'];
        picture?:     PropDesc['picture'];
        edit?:        PropDesc['edit'];
        description?: string;
        /** A data source's input can't read its own outputs. */
        source?:      string;
        /** Always a typed value (a parameter's default): no choice of where it comes from. */
        fixed?:       boolean;
        /** Where it can come from, when not everywhere (the widget's layout: a value or a parameter). */
        kinds?:       BindingKind[];
        /** Inside a Repeat that repeats its components: it can show a field of the item. */
        item?:        boolean;
        /** The theme's colour and the option that's it, for a colour left to the theme (./theme-values.ts). */
        theme?:       { value: string; swatch?: string };
        /** How a typed value's widget looks, beyond the options and limits given (a node's input). */
        hints?:       WidgetHints;
        /** A List's items' fields
         * (docs/editors/layout-editor/interface-and-bindings.md#list-parameters); none, text. */
        fields?:      ListItemField[];
        /** Its promise, if any, settles once the change is saved. */
        onchange:     (b: Binding | undefined) => unknown;
    }

    let {
        widget, id, label, type, binding, default: fallback, options, multiline, min, max, subtype, picture, edit, description, source, fixed = false, kinds, item = false, hints, fields, theme, onchange
    }: Props = $props();

    const kind = $derived<BindingKind>(binding?.kind ?? 'static');

    /** Only what's set, so a hint isn't hidden by an option left out. */
    const defined = (o: Record<string, unknown>) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined));

    const KINDS: { kind: BindingKind; label: string; icon: string; description: string }[] = $derived([
        { kind: 'static', label: t('Value'), icon: 'lucide:pencil', description: tip('A value typed here') },
        { kind: 'param', label: t('Parameter'), icon: 'lucide:variable', description: tip('One of the widget’s parameters, set where it’s placed') },
        { kind: 'output', label: t('Data Output'), icon: 'lucide:database', description: tip('An output of a data source’s last run') },
        // A data source's input takes values, never a list of options.
        ...(source ? [] : [{ kind: 'options' as const, label: t('Data Menu'), icon: 'lucide:list', description: tip('The options of a data source’s menu input, known before it runs') }]),
        { kind: 'control', label: t('Control'), icon: 'lucide:mouse-pointer-click', description: tip('What a control in the widget holds now') },
        ...(item || kind === 'item' ? [{ kind: 'item' as const, label: t('Item'), icon: 'lucide:repeat', description: tip('A field of the item the Repeat draws it for') }] : [])
    ]);

    const params = $derived(widget.parameters.map((p) => ({ value: p.id, label: `${p.name} (${p.type})` })));
    const outputs = $derived(
        widget.sources
            .filter((s) => s.id !== source)
            .flatMap((s) => (s.target?.outputs ?? []).map((o) => ({ value: `${s.id}/${o.id}`, label: `${s.name} › ${s.node ? t.node(o.name, undefined, nodeDef(s.node)?.outputs.find((x) => x.id === o.id)?.context) : o.name}` })))
    );
    /** Each data source's inputs that are menus, by what their targets say. */
    const menus = $derived(
        widget.sources.flatMap((s) => {
            const tg = sourceTarget(s);
            return (tg?.inputs ?? [])
                .filter((i) => tg?.hints?.[i.id]?.options?.length)
                .map((i) => ({ value: `${s.id}/${i.id}`, label: `${s.name} › ${s.node ? t.node(i.name, undefined, nodeDef(s.node)?.inputs.find((x) => x.id === i.id)?.context) : i.name}` }));
        })
    );
    const controlList = $derived(
        widget.components
            .filter((c) => describe(c.type).value)
            .map((c) => {
                const d = describe(c.type);
                const named = c.props.label?.kind === 'static' ? String(c.props.label.value ?? '') : '';
                return { value: c.id, label: named ? `${named} (${d.label})` : d.label };
            })
    );

    /** A yes or no from a control that holds something else (a Choice, a Button Group): it's yes
        while the control holds the value `equals` names, picked from its options when they're typed
        (docs/editors/layout-editor/layout.md#visible). */
    function offeredBy(component: string | undefined): { value: string; label: string }[] | undefined {
        if (type !== 'bool') return undefined;
        const c = widget.components.find((x) => x.id === component);
        if (!c || describe(c.type).value === 'bool' || !describe(c.type).value) return undefined;
        const o = c.props.options;
        return o?.kind === 'static' ? optionItems(listOf(o.value)).options : [];
    }
    const offered = $derived(kind === 'control' ? offeredBy(binding?.component) : undefined);

    /** A control chosen: for a yes or no, its first option, so it's shown by one at once. */
    function toControl(component: string | undefined): Binding {
        const first = offeredBy(component)?.[0]?.value;
        return { kind: 'control', component, ...(first !== undefined ? { equals: first } : {}) };
    }

    function equalsDone(input: HTMLInputElement) {
        const v = input.value;
        if (v === (binding?.equals ?? '')) return;
        onchange({ kind: 'control', component: binding?.component, ...(v ? { equals: v } : {}) });
    }

    function choose(k: BindingKind) {
        if (k === kind) return;
        if (k === 'static') onchange({ kind: 'static', value: fallback });
        else if (k === 'param') onchange({ kind: 'param', param: params[0]?.value });
        else if (k === 'output') {
            const [s, o] = (outputs[0]?.value ?? '/').split('/');
            onchange({ kind: 'output', source: s, output: o });
        } else if (k === 'options') {
            const [s, i] = (menus[0]?.value ?? '/').split('/');
            onchange({ kind: 'options', source: s, input: i });
        } else if (k === 'item') onchange({ kind: 'item' });
        else onchange(toControl(controlList[0]?.value));
    }

    const kind_items = (): MenuButtonItem[] =>
        KINDS.filter((k) => !kinds || kinds.includes(k.kind)).map((k) => ({
            id: k.kind,
            label: k.label,
            icon: k.icon,
            description: k.description,
            checked: k.kind === kind,
            disabled:
                (k.kind === 'param' && !params.length) ||
                (k.kind === 'output' && !outputs.length) ||
                (k.kind === 'options' && !menus.length) ||
                (k.kind === 'control' && !controlList.length),
            onclick: () => choose(k.kind)
        }));

    // ── A typed value ────────────────────────────────────────────────────────

    let draft = $state<{ v: unknown } | null>(null);
    let timer: ReturnType<typeof setTimeout> | undefined;
    const shown = $derived(draft ? draft.v : binding?.kind === 'static' && binding.value !== undefined ? binding.value : fallback);
    const socket = $derived.by(() => {
        const s = interfaceInput({ id, name: label, type, default: fallback, description }, { ...hints, ...defined({ options, multiline, subtype, min, max, picture }) });
        // A number's slider (an Image's Opacity), which a group's interface input doesn't take.
        if (s.input && s.type.widget === 'number' && (subtype === 'percentage' || subtype === 'pixel')) s.input.subtype = subtype;
        return s;
    });

    /** A widget whose every change is a pick, never keystrokes or a drag: saved at once. */
    const PICKED = new Set(['enum', 'toggle', 'model']);
    const picked = $derived(PICKED.has(socket.type.widget ?? ''));

    // A typed value waits for a pause, held for the layout it was typed in (flushEdits): Save, a
    // blur or leaving the layout applies it at once, and it never lands on another layout.
    let at = '';
    let release: (() => void) | undefined;
    function typed(v: unknown) {
        draft = { v };
        clearTimeout(timer);
        timer = setTimeout(save, 600);
        if (!release) {
            at = widget.key;
            release = holdEdit(at, save);
        }
    }

    function save() {
        clearTimeout(timer);
        timer = undefined;
        release?.();
        release = undefined;
        const d = draft;
        if (!d) return;
        if (widget.key !== at) {
            draft = null;
            return;
        }
        // Shown until it's saved: showing the old value in between moved the cursor to the end (138f).
        void Promise.resolve(onchange({ kind: 'static', value: $state.snapshot(d.v) })).finally(() => {
            if (draft === d) draft = null;
        });
    }

    /** A whole new value at once (a pick, a chart's starting point), over what was being typed. */
    function replace(v: unknown) {
        clearTimeout(timer);
        timer = undefined;
        release?.();
        release = undefined;
        draft = null;
        onchange({ kind: 'static', value: v });
    }

    $effect(() => () => {
        if (timer) save();
    });

    // JSON is typed as text and kept once it parses.
    let json_text = $state<string | null>(null);
    const json_shown = $derived(json_text ?? (shown === undefined ? '' : JSON.stringify(shown, null, 1)));

    function json_done() {
        if (json_text === null) return;
        const trimmed = json_text.trim();
        try {
            const v = trimmed ? JSON.parse(trimmed) : null;
            json_text = null;
            onchange({ kind: 'static', value: v });
        } catch {
            report('warning', rpt('{name}: that isn’t JSON (a list is {list}, an object {object}).', { name: label, list: '[ … ]', object: '{ … }' }));
        }
    }

    const stop = (e: KeyboardEvent) => e.stopPropagation();

    /** An item's field, typed: empty shows the item itself. */
    function field_done(input: HTMLInputElement) {
        const v = input.value.trim();
        if (v !== (binding?.field ?? '')) onchange({ kind: 'item', ...(v ? { field: v } : {}) });
    }
    const icon = $derived(KINDS.find((k) => k.kind === kind)?.icon ?? 'lucide:pencil');

</script>

{#if edit === 'effects'}
    <!-- A stack edited as one, never bound. The layout's own surface is the one given its kinds. -->
    <EffectsField {widget} {label} {binding} own={kinds === undefined} {onchange} />
{:else}
<div class="bf" data-tooltip={description || undefined}>
    {#if !fixed}
    <div class="bf-kind">
        <MenuButton size="xs" compact {icon} aria_label={t('Where {name} comes from', { name: label })} tooltip={tip('Where it comes from: {kind}', { kind: KINDS.find((k) => k.kind === kind)?.label ?? '' })} heading={t('{name} comes from', { name: label })} items={kind_items} />
    </div>
    {/if}
    <div class="bf-field" onfocusout={() => timer && save()}>
        {#if kind === 'static'}
            {#if edit === 'icon'}
                <IconPicker compact {label} value={String(shown ?? '')} none={t('No Icon')} onchange={(v) => onchange({ kind: 'static', value: v })} />
            {:else if edit === 'link'}
                <LinkField layout={widget.key} {label} value={String(shown ?? '')} ontype={typed} onpick={replace} />
            {:else if edit === 'links'}
                <LinksField layout={widget.key} {label} value={shown} ontype={typed} onpick={replace} />
            {:else if edit}
                <ColourField {label} options={options ?? []} kind={edit} {theme} value={String(shown ?? '')} onpick={replace} ontype={typed} />
            {:else if type === 'list'}
                <ListWidget {label} value={shown} {fields} ontype={typed} onpick={replace}>
                    {#snippet link(name, v, set)}
                        <LinkField layout={widget.key} label={name} value={v} ontype={(x) => set(x, false)} onpick={(x) => set(x, true)} />
                    {/snippet}
                </ListWidget>
            {:else if type === 'chart'}
                <ChartField {label} value={shown} ontype={typed} onstart={replace} />
            {:else if type === 'json' || type === 'any'}
                <TextArea compact label={label} value={json_shown} height="3.5rem" oninput={(e) => (json_text = (e.currentTarget as HTMLTextAreaElement).value)} onblur={json_done} onkeydown={stop} />
            {:else}
                <SocketWidget {socket} value={shown} onchange={picked ? replace : typed} />
            {/if}
        {:else if kind === 'param'}
            <Select compact {label} options={params} value={binding?.param ?? ''} placeholder={t('Choose…')} onchange={(o) => o && onchange({ kind: 'param', param: o.value })} />
        {:else if kind === 'output'}
            <Select
                compact
                {label}
                options={outputs}
                value={binding?.source && binding.output ? `${binding.source}/${binding.output}` : ''}
                placeholder={outputs.length ? t('Choose…') : t('No data source has outputs')}
                onchange={(o) => { if (o) { const [s, out] = o.value.split('/'); onchange({ kind: 'output', source: s, output: out }); } }}
            />
        {:else if kind === 'options'}
            <Select
                compact
                {label}
                options={menus}
                value={binding?.source && binding.input ? `${binding.source}/${binding.input}` : ''}
                placeholder={menus.length ? t('Choose…') : t('No data source has a menu')}
                onchange={(o) => { if (o) { const [s, i] = o.value.split('/'); onchange({ kind: 'options', source: s, input: i }); } }}
            />
        {:else if kind === 'item'}
            {#key binding?.field}
                <TextField
                    compact
                    {label}
                    value={binding?.field ?? ''}
                    placeholder={t('The whole item')}
                    helper={tip('A field of each item, matched by name; empty for the item itself')}
                    onblur={(e) => field_done(e.currentTarget as HTMLInputElement)}
                    onkeydown={(e) => { stop(e); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
                />
            {/key}
        {:else}
            <Select compact {label} options={controlList} value={binding?.component ?? ''} placeholder={t('Choose…')} onchange={(o) => o && onchange(toControl(o.value))} />
            {#if offered}
                <div class="bf-is">
                    {#if offered.length}
                        <Select compact label={t('Is')} options={offered} value={binding?.equals ?? ''} placeholder={t('Choose…')} onchange={(o) => o && onchange({ kind: 'control', component: binding?.component, equals: o.value })} />
                    {:else}
                        {#key binding?.equals}
                            <TextField
                                compact
                                label={t('Is')}
                                value={binding?.equals ?? ''}
                                placeholder={t('Any value it converts to yes')}
                                helper={tip('Yes while the control holds this value; empty for its value converted')}
                                onblur={(e) => equalsDone(e.currentTarget as HTMLInputElement)}
                                onkeydown={(e) => { stop(e); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
                            />
                        {/key}
                    {/if}
                </div>
            {/if}
        {/if}
    </div>
</div>
{/if}

<style>

    .bf {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-3xs);
        min-width:   0;
    }

    .bf-kind {
        flex:        none;
        display:     flex;
        align-items: center;
        height:      var(--control-compact-height);
    }

    .bf-field {
        flex:      1;
        min-width: 0;
    }

    .bf-is { margin-top: var(--space-3xs); }

</style>
