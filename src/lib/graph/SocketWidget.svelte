<!-- The inline widget for a socket's value, picked by the socket type's widget kind.
     Widgets are design-system components in their compact form; a full-page form (an agent's
     settings) asks for the regular one, with the label above. -->
<script lang="ts">

    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import VectorField from '#lib/components/VectorField.svelte';
    import type { ResolvedSocket } from './types.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import CurveMapping from '#lib/components/CurveMapping.svelte';
    import ColourWidget from './widgets/ColourWidget.svelte';
    import DateWidget from './widgets/DateWidget.svelte';
    import ListWidget from './widgets/ListWidget.svelte';
    import MarksWidget from './widgets/MarksWidget.svelte';
    import ModelWidget from './widgets/ModelWidget.svelte';
    import PathWidget from './widgets/PathWidget.svelte';
    import SuggestWidget from './widgets/SuggestWidget.svelte';
    import ToolsWidget from './widgets/ToolsWidget.svelte';

    interface Props {
        socket:   ResolvedSocket;
        value:    unknown;
        onchange: (value: unknown) => void;
        /** False in full-page forms: the label above and the field drawn on its own. Colour and
            tools widgets stay compact rows. */
        compact?: boolean;
        /** A file path's Folder input (`input.folder`) on the same node, when it has a widget: a
            picked file fills both. */
        folder?:  { value: string; onchange: (value: string) => void };
        /** Swaps the node for another type: a model field whose kind a menu picks offers it
            where models are files (docs/graph/nodes/menus-and-panels.md#a-model-kind-from-a-menu).
            */
        onswap?:  (type: string) => void;
        /** The node's id, in a node editor: a Marks widget draws on its picture. */
        node?:    string;
        /** A number that may be unset: empty shows nothing, and typing it empty calls this. */
        onclear?: () => void;
        /** The value its suggestions are for (`suggest_by`: a Profile's Model), from the node. */
        by?:      string;
    }

    let { socket: s, value, onchange, compact = true, folder, onswap, node, by, onclear }: Props = $props();

    // Matches the engine's coercion, so text such as "off" isn't shown as on.
    const asBool = (v: unknown) =>
        typeof v === 'string' ? ['true', 'on', 'yes', '1'].includes(v.trim().toLowerCase()) : Boolean(v);

    // A vector has as many numbers as its type's default; a value of another length (from an
    // older workflow, or JSON) is cut or filled with zeros, as the engine coerces it.
    function asVector(v: unknown): number[] {
        const n = Array.isArray(s.type.default) ? s.type.default.length : 3;
        const list = Array.isArray(v) ? v : typeof v === 'number' ? Array(n).fill(v) : [];
        return Array.from({ length: n }, (_, i) => (Number.isFinite(Number(list[i])) ? Number(list[i]) : 0));
    }

    const options = $derived(s.input?.options ?? []);
    const text = (e: Event) => onchange((e.currentTarget as HTMLInputElement | HTMLTextAreaElement).value);

    // Keys typed in a widget must not reach the editor's shortcuts (H, X, Shift+A…).
    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>

<!-- nodrag/nowheel: pressing or scrolling a widget mustn't move the canvas. -->
<div class="sw nodrag nowheel" role="presentation" onkeydown={stop}>
    {#if s.type.widget === 'number'}
        <NumberField
            {compact}
            value={onclear && (value === undefined || value === null || value === '') ? NaN : Number(value)}
            {onclear}
            label={s.label}
            integer={s.type.id === 'int'}
            min={s.input?.min}
            max={s.input?.max}
            soft_min={s.input?.soft_min}
            soft_max={s.input?.soft_max}
            step={s.input?.step}
            slider={s.input?.subtype === 'factor' || s.input?.subtype === 'percentage' || s.input?.subtype === 'pixel'}
            {onchange}
        />
    {:else if s.type.widget === 'vector'}
        <VectorField {compact} value={asVector(value)} label={s.label} step={s.input?.step} {onchange} />
    {:else if s.type.widget === 'toggle'}
        <div class="sw-row"><Switch {compact} checked={asBool(value)} label={s.label} {onchange} /></div>
    {:else if s.type.widget === 'enum'}
        <Select
            {compact}
            label={s.label}
            value={String(value)}
            {options}
            disabled={!options.length}
            placeholder={options.length ? t('Choose…') : s.input?.menu_of ? t('Add an item') : t('Link to a menu inside the group')}
            onchange={(o) => o && onchange(o.value)}
        />
    {:else if s.type.widget === 'curve'}
        <!-- Its channels the input's kind; an interface socket's, the value's own. Tone is the
             compositor's, so RGB Curves'. -->
        <CurveMapping {value} label={s.label} kind={s.input?.subtype || undefined} tone={s.input?.subtype === 'rgb'} {onchange} />
    {:else if s.type.widget === 'colour'}
        <ColourWidget value={String(value)} label={s.label} {onchange} />
    {:else if s.type.widget === 'tools' || s.type.widget === 'skills'}
        <ToolsWidget kind={s.type.widget} label={s.label} {value} {onchange} />
    {:else if s.type.widget === 'list'}
        <ListWidget {compact} label={s.label} {value} fields={s.input?.fields} ontype={onchange} onpick={onchange} />
    {:else if s.type.widget === 'marks'}
        <MarksWidget label={s.label} {value} {onchange} {node} input={s.id} />
    {:else if s.type.widget === 'model'}
        <ModelWidget {compact} value={String(value ?? '')} label={s.label} kind={s.input?.subtype ?? ''} {onchange} onswap={s.input?.subtype_by_menu ? onswap : undefined} />
    {:else if s.input?.suggest}
        <SuggestWidget {compact} value={String(value ?? '')} label={s.label} source={s.input.suggest} uses_default={s.input.uses_default} {by}
            placeholder={s.input.suggest === 'model_profiles' ? t('None') : undefined} {onchange} />
    {:else if s.input?.subtype === 'date'}
        <DateWidget {compact} value={String(value ?? '')} label={s.label} {onchange} />
    {:else if s.input?.subtype === 'file_path' || s.input?.subtype === 'dir_path'}
        <PathWidget {compact} value={String(value ?? '')} label={s.label} subtype={s.input.subtype} picture={s.input.picture} placeholder={s.input.placeholder} {folder} {onchange} />
    {:else if s.input?.multiline}
        <TextArea {compact} label={s.label} value={String(value ?? '')} height="3.5rem" oninput={text} />
    {:else}
        <TextField {compact} label={s.label} value={String(value ?? '')} oninput={text} />
    {/if}
</div>

<style>

    .sw {
        width:     100%;
        min-width: 0;
    }

    .sw-row {
        display:     flex;
        align-items: center;
        height:      var(--control-compact-height);
    }

</style>
