<!-- Text with variables in it as chips, kept as `{{variable}}`: typed in, with a button that picks
     a variable from a grouped list to put where the caret was. -->
<script lang="ts">

    import { tick } from 'svelte';

    import FormField   from './FormField.svelte';
    import Icon        from './Icon.svelte';
    import PickerList  from './PickerList.svelte';
    import PickerPanel from './PickerPanel.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    export interface VariableOption {
        value: string;
        label: string;
    }

    export interface VariableGroup {
        heading?: string;
        items:    VariableOption[];
    }

    interface Props {
        options:      VariableGroup[];
        label?:       string;
        helper?:      string;
        error?:       string;
        placeholder?: string;
        value?:       string;    // plain text with {{variable}} syntax
        onchange?:    (content: string) => void;
        onselect?:    (variable: string) => void;
    }

    let {
        options,
        label,
        helper,
        error,
        placeholder: given_placeholder,
        value,
        onchange,
        onselect,
    }: Props = $props();
    const placeholder = $derived(given_placeholder ?? t('Type your message…'));

    let editor_el:  HTMLDivElement  | undefined = $state();
    let btn_el:     HTMLButtonElement | undefined = $state();
    let is_focused  = $state(false);
    let has_content = $state(false);
    let open        = $state(false);
    let panel_style = $state('');
    let last_range: Range | null = null;

    const all_items = $derived(options.flatMap(g => g.items));

    // ---- DOM helpers ----

    function get_plain_text(el: HTMLElement): string {
        const clone = el.cloneNode(true) as HTMLElement;
        clone.querySelectorAll('[data-variable]').forEach(span => {
            const v = span.getAttribute('data-variable');
            span.replaceWith(`{{${v}}}`);
        });
        clone.querySelectorAll('br').forEach(br => br.replaceWith('\n'));
        return clone.textContent ?? '';
    }

    // Text and names as HTML: a value can come from an imported file, so nothing in it is markup.
    function escaped(s: string): string {
        return s.replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
    }

    function init_content(content: string) {
        if (!editor_el) return;
        // Text and {{variable}} in turn: the split keeps each variable at an odd index.
        const html = content.split(/(\{\{[^}]+\}\})/).map((part, i) => {
            if (i % 2 === 0) return escaped(part).replace(/\n/g, '<br>');
            const v    = part.slice(2, -2);
            const item = all_items.find(o => o.value === v);
            const lbl  = item?.label ?? v;
            return `<span data-variable="${escaped(v)}" contenteditable="false" class="vi-chip">${escaped(lbl)}</span>`;
        }).join('');
        editor_el.innerHTML = html;
        has_content = get_plain_text(editor_el).trim().length > 0;
    }

    $effect(() => {
        if (editor_el && value !== undefined) {
            const current = get_plain_text(editor_el);
            if (current !== value) init_content(value);
        }
    });

    // ---- Handlers ----

    function handle_input() {
        if (!editor_el) return;
        const plain = get_plain_text(editor_el);
        has_content = plain.trim().length > 0;
        onchange?.(plain);
    }

    function handle_focus() {
        is_focused = true;
        save_range();
    }

    function handle_blur() {
        is_focused = false;
    }

    function handle_keydown(e: KeyboardEvent) {
        // Prevent editing inside variable chips
        const sel = window.getSelection();
        if (sel && sel.rangeCount > 0) {
            const range = sel.getRangeAt(0);
            const chip = (range.startContainer as Element).closest?.('[data-variable]')
                      ?? (range.startContainer.parentElement?.closest('[data-variable]'));
            if (chip && !e.metaKey && !e.ctrlKey) e.preventDefault();
        }
    }

    function handle_paste(e: ClipboardEvent) {
        e.preventDefault();
        const text = e.clipboardData?.getData('text/plain') ?? '';
        const sel = window.getSelection();
        if (!sel || sel.rangeCount === 0) return;
        const range = sel.getRangeAt(0);
        range.deleteContents();
        const node = document.createTextNode(text);
        range.insertNode(node);
        range.setStartAfter(node);
        range.collapse(true);
        sel.removeAllRanges();
        sel.addRange(range);
    }

    function save_range() {
        const sel = window.getSelection();
        if (sel && sel.rangeCount > 0) {
            last_range = sel.getRangeAt(0).cloneRange();
        }
    }

    // ---- Variable picker ----

    function open_picker() {
        if (!btn_el) return;
        const r    = btn_el.getBoundingClientRect();
        const vh   = window.innerHeight;
        const vert = (vh - r.bottom >= 200 || vh - r.bottom >= r.top)
            ? `top:${r.bottom + 4}px`
            : `bottom:${vh - r.top + 4}px`;
        panel_style = `${vert};right:${window.innerWidth - r.right}px;width:15rem`;
        open  = true;
    }

    function close_picker() { open = false; }

    function toggle_picker(e: MouseEvent) {
        e.stopPropagation();
        if (open) close_picker(); else open_picker();
    }

    // Save range on mousedown (before focus moves to button)
    function btn_mousedown() { save_range(); }

    async function insert_variable(opt: VariableOption) {
        close_picker();

        await tick();
        const editor = editor_el;
        if (!editor) return;

        editor.focus();

        const sel = window.getSelection();
        if (!last_range || !editor.contains(last_range.commonAncestorContainer)) {
            const range = document.createRange();
            range.selectNodeContents(editor);
            range.collapse(false);
            sel?.removeAllRanges();
            sel?.addRange(range);
        } else {
            sel?.removeAllRanges();
            sel?.addRange(last_range);
        }

        if (sel && sel.rangeCount > 0) {
            const range = sel.getRangeAt(0);
            range.deleteContents();

            const span = document.createElement('span');
            span.dataset.variable = opt.value;
            span.contentEditable  = 'false';
            span.className        = 'vi-chip';
            span.textContent      = opt.label;
            range.insertNode(span);
            range.setStartAfter(span);
            range.collapse(true);
            sel.removeAllRanges();
            sel.addRange(range);
        }

        const plain = get_plain_text(editor);
        has_content = plain.trim().length > 0;
        onchange?.(plain);
        onselect?.(opt.value);
    }

</script>

<FormField {label} {helper} {error}>
    <div class="vi-row" class:is-error={!!error} class:is-focused={is_focused}>

        <div class="vi-editor-wrap">
            <div
                bind:this={editor_el}
                class="vi-editor"
                contenteditable="true"
                role="textbox"
                tabindex="0"
                aria-multiline="true"
                aria-label={label ?? placeholder}
                aria-invalid={!!error}
                oninput={handle_input}
                onfocus={handle_focus}
                onblur={handle_blur}
                onkeydown={handle_keydown}
                onpaste={handle_paste}
                onmouseup={save_range}
                onkeyup={save_range}
            ></div>
            {#if !has_content && !is_focused}
                <p class="vi-placeholder" aria-hidden="true">{placeholder}</p>
            {/if}
        </div>

        <button
            bind:this={btn_el}
            type="button"
            class="vi-picker-btn"
            class:is-open={open}
            aria-label={t('Insert variable')}
            aria-haspopup="listbox"
            aria-expanded={open}
            onmousedown={btn_mousedown}
            onclick={toggle_picker}
        >
            <Icon icon="lucide:braces" size="1rem" colour="currentColor" />
            <Icon icon="lucide:chevron-down" size="0.75rem" colour="currentColor" />
        </button>

    </div>

    {#if open}
        <PickerPanel anchor={btn_el} style={panel_style} onclose={close_picker}>
            <PickerList groups={options} search_placeholder={t('Search variables…')} empty_label={t('No variables found.')}
                aria_label={t('Variables')} onpick={(item) => void insert_variable(item)} />
        </PickerPanel>
    {/if}

</FormField>

<style>

    /* ---- Editor row ---- */

    .vi-row {
        display:       flex;
        align-items:   flex-start;
        gap:           var(--space-xs);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-xl);
        background:    var(--colour-bg-surface);
        padding-block:       var(--space-xs);
        padding-inline:       var(--space-sm) var(--space-xs);
        transition:    border-color var(--duration-fast) var(--ease-out),
                       box-shadow   var(--duration-fast) var(--ease-out);
    }

    .vi-row:hover:not(.is-focused) { border-color: var(--colour-border-strong); }
    .vi-row.is-focused             { border-color: var(--colour-border-focus); box-shadow: var(--shadow-focus-ring); }
    .vi-row.is-error               { border-color: var(--colour-border-error); }

    /* ---- Editor ---- */

    .vi-editor-wrap {
        flex:     1;
        position: relative;
        min-height: 2rem;
    }

    .vi-editor {
        width:       100%;
        min-height:  2rem;
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-primary);
        outline:     none;
        line-height: var(--font-leading-normal);
        word-break:  break-word;
    }

    .vi-placeholder {
        position:       absolute;
        inset:          0;
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-sm);
        color:          var(--colour-text-tertiary);
        opacity:        0.65;
        pointer-events: none;
        margin:         0;
        line-height:    var(--font-leading-normal);
    }

    /* Variable chips (injected into contenteditable) */
    :global(.vi-chip) {
        display:        inline-flex;
        align-items:    center;
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-xs);
        font-weight:    var(--font-weight-medium);
        color:          var(--colour-text-secondary);
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-sm);
        padding:        0 0.25rem;
        margin:         0 0.125rem;
        cursor:         default;
        user-select:    none;
        vertical-align: middle;
    }

    /* ---- Picker button ---- */

    .vi-picker-btn {
        all:            unset;
        box-sizing:     border-box;
        display:        flex;
        align-items:    center;
        gap:            var(--space-3xs);
        height:         2rem;
        padding:        0 var(--space-xs);
        border-radius:  var(--radius-md);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        color:          var(--colour-text-secondary);
        cursor:         pointer;
        flex-shrink:    0;
        transition:     background     var(--duration-fast) var(--ease-out),
                        border-color   var(--duration-fast) var(--ease-out),
                        color          var(--duration-fast) var(--ease-out);
    }

    .vi-picker-btn:hover,
    .vi-picker-btn.is-open {
        background:   var(--colour-state-hover);
        border-color: var(--colour-border-strong);
        color:        var(--colour-text-primary);
    }

</style>
