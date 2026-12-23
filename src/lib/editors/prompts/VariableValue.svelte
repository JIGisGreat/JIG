<!-- A value for one of a prompt's variables, with the control its type takes: a number field,
     a switch, or text (JSON as text, read when it's changed). Used for defaults and the Try
     form; compact unless it's in a full-page form. -->
<script lang="ts">

    import { rpt } from '#lib/i18n/i18n.svelte.ts';
    import NumberField from '#lib/components/NumberField.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { report } from '#lib/app/engine.svelte.ts';

    interface Props {
        type:         string;
        value:        unknown;
        label:        string;
        placeholder?: string;
        onchange:     (value: unknown) => void;
        compact?:     boolean;
    }

    let { type, value, label, placeholder = '', onchange, compact = true }: Props = $props();

    const shown = $derived(value === null || value === undefined ? '' : type === 'json' ? JSON.stringify(value) : String(value));

    function text(e: Event) {
        const raw = (e.currentTarget as HTMLInputElement).value;
        if (type !== 'json') return onchange(raw === '' ? null : raw);
        if (!raw.trim()) return onchange(null);
        try {
            onchange(JSON.parse(raw));
        } catch {
            report('error', rpt("{field}: that isn't JSON", { field: label }));
        }
    }

</script>

{#if type === 'int' || type === 'float'}
    <NumberField {compact} {label} integer={type === 'int'} value={typeof value === 'number' ? value : Number(value) || 0} onchange={(v) => onchange(v)} />
{:else if type === 'bool'}
    <Switch {compact} {label} checked={!!value} onchange={(v) => onchange(v)} />
{:else}
    <TextField {compact} {label} {placeholder} value={shown} onchange={text} onkeydown={(e) => e.stopPropagation()} />
{/if}
