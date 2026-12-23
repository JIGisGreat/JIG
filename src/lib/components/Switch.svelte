<script lang="ts">

    interface Props {
        checked?:  boolean;
        label?:    string;
        disabled?: boolean;
        size?:      string;
        font_size?: string;
        /** Node-editor size; `size` and `font_size` still override it. */
        compact?:   boolean;
        /** Accessible name when there's no visible label. */
        aria_label?: string;
        onchange?: (checked: boolean) => void;
    }

    let {
        checked  = $bindable(false),
        label,
        disabled  = false,
        compact   = false,
        aria_label,
        size      = compact ? '0.875rem' : '1.25rem',
        font_size = compact ? 'var(--control-compact-font-size)' : 'var(--font-size-sm)',
        onchange,
    }: Props = $props();

</script>

<label
    class="switch"
    class:is-disabled={disabled}
    style="--switch-size: {size}; --switch-font-size: {font_size};"
>
    <input
        type="checkbox"
        class="switch-input"
        aria-label={label ? undefined : aria_label}
        checked={checked}
        {disabled}
        onchange={(e) => {
            checked = (e.currentTarget as HTMLInputElement).checked;
            onchange?.(checked);
        }}
    />
    <span class="switch-track">
        <span class="switch-thumb"></span>
    </span>
    {#if label}
        <span class="switch-label">{label}</span>
    {/if}
</label>

<style>

    .switch {
        display:     inline-flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
        cursor:      pointer;
        user-select: none;
    }

    .switch.is-disabled {
        cursor:  not-allowed;
        opacity: 0.5;
    }

    /* Visually hidden but focusable */
    .switch-input {
        position:   absolute;
        width:      1px;
        height:     1px;
        padding:    0;
        margin:     -1px;
        overflow:   hidden;
        clip:       rect(0, 0, 0, 0);
        white-space: nowrap;
        border-width: 0;
    }

    .switch-track {
        position:      relative;
        width:         calc(var(--switch-size) * 1.8);
        height:        var(--switch-size);
        background:    var(--colour-switch-inner);
        border-radius: calc(var(--switch-size) / 2 * var(--switch-roundness));
        flex-shrink:   0;
        transition:    background var(--duration-fast) var(--ease-out),
                       box-shadow  var(--duration-fast) var(--ease-out);
    }

    .switch-thumb {
        position:      absolute;
        top:           2px;
        inset-inline-start:          2px;
        width:         calc(var(--switch-size) - 4px);
        height:        calc(var(--switch-size) - 4px);
        background:    var(--colour-switch-item);
        border-radius: calc((var(--switch-size) - 4px) / 2 * var(--switch-roundness));
        box-shadow:    0 1px 3px rgba(0, 0, 0, 0.2);
        transition:    transform var(--duration-fast) var(--ease-in-out);
    }

    /* Checked */
    .switch-input:checked + .switch-track {
        background: var(--colour-switch-inner-selected);
    }

    .switch-input:checked + .switch-track .switch-thumb {
        transform: translateX(calc(var(--switch-size) * 0.8));
    }

    .switch-input:checked + .switch-track .switch-thumb:dir(rtl) {
        transform: translateX(calc(var(--switch-size) * -0.8));
    }

    /* Focus */
    .switch-input:focus-visible + .switch-track {
        box-shadow: var(--shadow-focus-ring);
    }

    /* Hover */
    .switch:not(.is-disabled):hover .switch-track {
        background: color-mix(in srgb, var(--colour-switch-inner), var(--colour-text-primary) 12%);
    }

    .switch:not(.is-disabled):hover .switch-input:checked + .switch-track {
        background: color-mix(in srgb, var(--colour-switch-inner-selected), var(--colour-text-primary) 15%);
    }

    .switch-label {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-family: var(--font-family-body);
        font-size:   var(--switch-font-size);
        font-weight: var(--font-weight-regular);
        color:       var(--colour-switch-text);
        line-height: var(--font-leading-none);
    }

</style>
