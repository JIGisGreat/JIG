<script lang="ts">

    import CompactLabel from './CompactLabel.svelte';
    import { portal } from '#lib/utils/portal.ts';
    import { COUNTRIES, countryNames, type Country } from './phone-countries.ts';

    import { ranked } from '#lib/utils/search.ts';
    import { t, textLanguage } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value?:       string;
        country?:     string;    // ISO code
        placeholder?: string;
        label?:       string;
        error?:       string;
        helper?:      string;
        disabled?:    boolean;
        /** One dense row (`--control-compact-*`): the label inside on the left, then the country
            and the number; the helper or error as a tooltip. */
        compact?:     boolean;
        onchange?:    (full: string, number: string, country: Country) => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        value      = $bindable(''),
        country    = $bindable('US'),
        placeholder: given_placeholder,
        label,
        error,
        helper,
        disabled   = false,
        compact    = false,
        onchange,
    }: Props = $props();
    const placeholder = $derived(given_placeholder ?? t('Phone number'));

    const _uid      = `ph-${Math.random().toString(36).slice(2, 7)}`;
    let dropdown    = $state(false);
    let search      = $state('');
    let trigger_el: HTMLElement | undefined = $state();
    let panel_el:   HTMLElement | undefined = $state();
    let panel_style = $state('');

    const selected = $derived(COUNTRIES.find(c => c.code === country) ?? COUNTRIES[19]);

    const names = $derived(countryNames(textLanguage()));
    const filtered_countries = $derived(
        ranked(COUNTRIES, search, c => [names.get(c.code) ?? c.name, c.dial])
    );

    function position_panel() {
        if (!trigger_el) return;
        const r  = trigger_el.getBoundingClientRect();
        const vh = window.innerHeight;
        const below = r.bottom + 4 + 280;
        if (below > vh && r.top > vh / 2) {
            panel_style = `position:fixed;left:${r.left}px;bottom:${vh - r.top + 4}px;width:${Math.max(r.width, 200)}px;`;
        } else {
            panel_style = `position:fixed;left:${r.left}px;top:${r.bottom + 4}px;width:${Math.max(r.width, 200)}px;`;
        }
    }

    function toggle_dropdown() {
        if (disabled) return;
        if (!dropdown) {
            position_panel();
            search = '';
        }
        dropdown = !dropdown;
    }

    function pick(c: Country) {
        country  = c.code;
        dropdown = false;
        const full = `${c.dial}${value}`;
        onchange?.(full, value, c);
    }

    function handle_input(e: Event) {
        value = (e.target as HTMLInputElement).value.replace(/[^\d\s\-().+]/g, '');
        const full = `${selected.dial}${value}`;
        onchange?.(full, value, selected);
    }

    // Esc closes the list, as every pop-up's (`utils/overlay_open.ts`, where `.ph-panel` is).
    function handle_keydown(e: KeyboardEvent) {
        if (!dropdown || e.key !== 'Escape') return;
        dropdown = false;
        trigger_el?.focus();
    }

    function handle_blur(e: FocusEvent) {
        const related = e.relatedTarget as Node | null;
        if (!panel_el?.contains(related) && !trigger_el?.contains(related)) {
            dropdown = false;
        }
    }

</script>

<svelte:window onkeydown={handle_keydown} />

<div class="ph-root" class:ph-disabled={disabled} class:is-compact={compact} data-tooltip={compact ? (error ?? helper) : undefined}>
    {#if label && !compact}
        <label for={_uid} class="ph-label">{label}</label>
    {/if}

    <div class="ph-field" style={surface} class:ph-error={!!error} class:has-label={!!label}>
        {#if label && compact}
            <CompactLabel text={label} for={_uid} fill />
        {/if}
        <!-- Country picker trigger -->
        <button
            class="ph-trigger"
            bind:this={trigger_el}
            type="button"
            {disabled}
            aria-expanded={dropdown}
            aria-label={t('Select country code')}
            onclick={toggle_dropdown}
            onblur={handle_blur}
        >
            <span class="ph-flag" aria-hidden="true">{selected.flag}</span>
            <span class="ph-dial">{selected.dial}</span>
            <span class="ph-caret" aria-hidden="true">▾</span>
        </button>

        <div class="ph-divider"></div>

        <!-- Number input -->
        <input
            id={_uid}
            class="ph-input"
            type="tel"
            {value}
            {placeholder}
            {disabled}
            autocomplete="tel-national"
            aria-label={label ?? t('Phone number')}
            aria-describedby={(error || helper) && !compact ? `${_uid}-hint` : undefined}
            oninput={handle_input}
        />
    </div>

    {#if compact}
        <!-- The helper or error is the tooltip. -->
    {:else if error}
        <p id="{_uid}-hint" class="ph-hint ph-hint-error" role="alert">{error}</p>
    {:else if helper}
        <p id="{_uid}-hint" class="ph-hint">{helper}</p>
    {/if}
</div>

<!-- Country dropdown -->
{#if dropdown}
    <div
        class="ph-panel"
        bind:this={panel_el}
        use:portal
        style={panel_style}
        role="presentation"
        onmousedown={(e) => e.preventDefault()}
    >
        <div class="ph-search-wrap">
            <input
                class="ph-search"
                type="search"
                bind:value={search}
                placeholder={t('Search…')}
                aria-label={t('Search countries')}
            />
        </div>
        <ul class="ph-list" role="listbox" aria-label={t('Countries')}>
            {#each filtered_countries as c}
                <li
                    class="ph-option"
                    class:ph-option-selected={c.code === country}
                    role="option"
                    aria-selected={c.code === country}
                    onmousedown={() => pick(c)}
                >
                    <span class="ph-flag" aria-hidden="true">{c.flag}</span>
                    <span class="ph-name">{names.get(c.code) ?? c.name}</span>
                    <span class="ph-dial-sm">{c.dial}</span>
                </li>
            {/each}
            {#if filtered_countries.length === 0}
                <li class="ph-empty">{t('No results')}</li>
            {/if}
        </ul>
    </div>
{/if}

<style>

    .ph-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
    }

    .ph-disabled {
        opacity:        0.45;
        pointer-events: none;
    }

    .ph-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    .ph-field {
        display:      flex;
        align-items:  center;
        border:       var(--border-width-sm) solid var(--colour-field-outline);
        border-radius: calc(var(--radius-lg) * var(--field-roundness));
        background:   var(--colour-field-inner);
        overflow:     hidden;
        transition:   border-color var(--duration-fast) var(--ease-out),
                      box-shadow   var(--duration-fast) var(--ease-out);
    }

    .ph-field:focus-within {
        border-color: var(--colour-border-focus);
        box-shadow:   var(--shadow-focus-ring);
    }

    .ph-error {
        border-color: var(--colour-border-error);
    }

    .ph-trigger {
        all:          unset;
        display:      flex;
        align-items:  center;
        gap:          var(--space-2xs);
        padding:      var(--space-xs) var(--space-sm);
        cursor:       pointer;
        white-space:  nowrap;
        flex-shrink:  0;
        transition:   background var(--duration-fast) var(--ease-out);
    }

    .ph-trigger:hover {
        background: var(--colour-state-hover);
    }

    .ph-flag { font-size: 1.125rem; line-height: 1; }
    .ph-dial { font-size: var(--font-size-sm); color: var(--colour-text-primary); font-variant-numeric: tabular-nums; }
    .ph-caret { font-size: 0.625rem; color: var(--colour-text-secondary); }

    .ph-divider {
        width:      1px;
        align-self: stretch;
        background: var(--colour-border-default);
        flex-shrink: 0;
    }

    .ph-input {
        flex:       1;
        border:     none;
        background: transparent;
        padding:    var(--space-xs) var(--space-sm);
        color:      var(--colour-field-text);
        font-size:  var(--font-size-sm);
        outline:    none;
        min-width:  0;
    }

    .ph-hint {
        font-size: var(--font-size-xs);
        color:     var(--colour-text-secondary);
        margin:    0;
    }

    .ph-hint-error {
        color: var(--colour-feedback-error);
    }

    /* Compact: one row, the label inside on the left, the country and the number after it. */
    .is-compact .ph-field {
        gap:           var(--space-2xs);
        height:        var(--control-compact-height);
        padding:       0 var(--control-compact-padding);
        font-size:     var(--control-compact-font-size);
        background:    var(--control-compact-bg);
        border:        none;
        border-radius: calc(var(--control-compact-radius) * var(--field-roundness));
        box-sizing:    border-box;
    }

    .is-compact .ph-field:hover        { background: var(--control-compact-bg-hover); }
    .is-compact .ph-field:focus-within { box-shadow: var(--shadow-focus-ring); }
    .is-compact .ph-error              { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-border-error); }

    .is-compact .ph-trigger {
        height:        100%;
        padding:       0 var(--space-3xs);
        border-radius: var(--control-compact-radius);
    }

    .is-compact .ph-trigger:hover { background: color-mix(in srgb, var(--control-compact-bg-hover), var(--colour-text-primary) 8%); }
    .is-compact .ph-trigger:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .is-compact .ph-flag,
    .is-compact .ph-dial { font-size: inherit; }
    .is-compact .ph-divider { display: none; }

    .is-compact .ph-input {
        height:    100%;
        padding:   0;
        font-size: inherit;
    }

    .is-compact .has-label .ph-input { flex: 0 1 8rem; }

    /* Dropdown panel */
    .ph-panel {
        z-index:       var(--z-popup);
        background:    var(--colour-bg-surface);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-lg);
        box-shadow:    var(--shadow-md);
        overflow:      hidden;
        max-height:    18rem;
        display:       flex;
        flex-direction: column;
    }

    .ph-search-wrap {
        padding:       var(--space-xs);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        flex-shrink:   0;
    }

    .ph-search {
        width:            100%;
        padding:          var(--space-2xs) var(--space-xs);
        border:           var(--border-width-sm) solid var(--colour-border-default);
        border-radius:    var(--radius-md);
        background:       var(--colour-bg-base);
        color:            var(--colour-text-primary);
        font-size:        var(--font-size-sm);
        outline:          none;
        box-sizing:       border-box;
    }

    .ph-list {
        list-style:  none;
        margin:      0;
        padding:     var(--space-2xs);
        overflow-y:  auto;
        scrollbar-width: thin;
    }

    .ph-option {
        display:      flex;
        align-items:  center;
        gap:          var(--space-xs);
        padding:      var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-md);
        cursor:        pointer;
        font-size:     var(--font-size-sm);
        color:         var(--colour-text-primary);
        transition:    background var(--duration-fast) var(--ease-out);
    }

    .ph-option:hover {
        background: var(--colour-state-hover);
    }

    .ph-option-selected {
        background:  color-mix(in srgb, var(--colour-accent) 10%, transparent);
        font-weight: var(--font-weight-semibold);
    }

    .ph-name { flex: 1; }

    .ph-dial-sm {
        font-size:            var(--font-size-xs);
        color:                var(--colour-text-secondary);
        font-variant-numeric: tabular-nums;
    }

    .ph-empty {
        padding:    var(--space-sm);
        font-size:  var(--font-size-sm);
        color:      var(--colour-text-secondary);
        text-align: center;
    }

</style>
