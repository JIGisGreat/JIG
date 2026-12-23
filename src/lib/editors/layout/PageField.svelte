<!-- A control in a Form as a published page draws it (docs/library/sites/forms.md#forms): a plain
     HTML field, named as the page sends it (./page-forms.ts), that works with no script, the
     browser checking what it can (Required, an email address, a number's range) before it's sent.
     The design system's controls need their script, so these are their look drawn on the browser's
     own fields, the theme's tokens on them. -->
<script lang="ts">

    import type { FullAutoFill } from 'svelte/elements';

    interface Props {
        kind:         string;
        name:         string;
        label:        string;
        required?:    boolean;
        value?:       unknown;
        placeholder?: string;
        options?:     string[];
        min?:         number;
        max?:         number;
        step?:        number;
        rows?:        number;
    }

    let { kind, name, label, required = false, value, placeholder = '', options = [], min, max, step, rows = 3 }: Props = $props();

    const TYPES: Record<string, string> = {
        text: 'text', email: 'email', url: 'url', phone: 'tel', number: 'number', range: 'range', date: 'date', time: 'time'
    };
    const AUTOFILL: Record<string, FullAutoFill> = { email: 'email', url: 'url', phone: 'tel' };

    const text = $derived(value === undefined || value === null ? '' : String(value));
    const chosen = $derived(new Set((Array.isArray(value) ? value : text.split(',')).map((v) => String(v).trim())));

</script>

{#if kind === 'checkbox'}
    <label class="pf pf-check">
        <input class="pf-box" type="checkbox" {name} value="on" checked={!!value} {required} />
        <span class="pf-label" translate="no">{label}</span>
    </label>
{:else if kind === 'choice' || kind === 'checkboxes'}
    <fieldset class="pf pf-group">
        <legend class="pf-label" translate="no">{label}</legend>
        {#each options as o, i (i)}
            <label class="pf-check">
                <input class="pf-box" type={kind === 'choice' ? 'radio' : 'checkbox'} {name} value={o} checked={chosen.has(o)} required={kind === 'choice' && required} />
                <span translate="no">{o}</span>
            </label>
        {/each}
    </fieldset>
{:else}
    <label class="pf">
        <span class="pf-label" translate="no">{label}</span>
        {#if kind === 'textarea'}
            <textarea class="pf-input" {name} {rows} {required} maxlength="10000">{text}</textarea>
        {:else if kind === 'select'}
            <select class="pf-input" {name} {required}>
                <option value="">{placeholder}</option>
                {#each options as o, i (i)}
                    <option value={o} selected={text === o}>{o}</option>
                {/each}
            </select>
        {:else}
            <input
                class="pf-input"
                class:pf-range={kind === 'range'}
                type={TYPES[kind] ?? 'text'}
                {name}
                value={text}
                {required}
                placeholder={placeholder || undefined}
                autocomplete={AUTOFILL[kind]}
                maxlength={kind === 'text' || kind === 'email' || kind === 'url' || kind === 'phone' ? 1000 : undefined}
                {min}
                {max}
                step={kind === 'number' ? (step ?? 'any') : step}
            />
        {/if}
    </label>
{/if}

<style>

    .pf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        margin:         0;
        padding:        0;
        border:         none;
        font-size:      var(--font-size-xs);
        color:          var(--colour-text-primary);
    }

    .pf-label {
        padding:     0;
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-medium);
        color:       var(--colour-text-secondary);
    }

    .pf-input {
        box-sizing:     border-box;
        inline-size:    100%;
        min-block-size: var(--size-xl);
        margin:         0;
        padding:        var(--space-2xs) var(--space-xs);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-md);
        background:     var(--colour-bg-surface);
        font:           inherit;
        color:          inherit;
    }

    textarea.pf-input { resize: vertical; }

    .pf-range {
        padding:      0;
        border:       none;
        background:   none;
        accent-color: var(--colour-accent);
    }

    .pf-input:focus-visible,
    .pf-box:focus-visible {
        outline:    none;
        box-shadow: var(--shadow-focus-ring);
    }

    .pf-group { gap: var(--space-2xs); }

    .pf-check {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-primary);
    }

    .pf-box {
        margin:       0;
        accent-color: var(--colour-accent);
    }

</style>
