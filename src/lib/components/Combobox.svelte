<!-- One or several (`multiple`) choices from grouped items: a trigger showing what's chosen, and a
     panel with a search field over the groups. `onsearch` is for items the owner fetches as the
     search changes. -->
<script lang="ts">

    import FormField     from './FormField.svelte';
    import PickerList    from './PickerList.svelte';
    import PickerPanel   from './PickerPanel.svelte';
    import PickerTrigger from './PickerTrigger.svelte';
    import { popup_below } from '#lib/utils/popup_style.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    export interface ComboboxItem {
        value:        string;
        label:        string;
        description?: string;
        icon?:        string;
        disabled?:    boolean;
    }

    export interface ComboboxGroup {
        heading?: string;
        items:    ComboboxItem[];
    }

    interface Props {
        groups:              ComboboxGroup[];
        label?:              string;
        helper?:             string;
        error?:              string;
        placeholder?:        string;
        search_placeholder?: string;
        empty_label?:        string;
        multiple?:           boolean;
        value?:              string | string[];
        disabled?:           boolean;
        onchange?:           (value: string | string[]) => void;
        onsearch?:           (query: string) => void;
    }

    let {
        groups,
        label,
        helper,
        error,
        placeholder,
        search_placeholder,
        empty_label,
        multiple           = false,
        value              = $bindable<string | string[]>(),
        disabled           = false,
        onchange,
        onsearch,
    }: Props = $props();

    const _uid = `cb-${Math.floor(Math.random() * 1e8)}`;

    let trigger_el: HTMLButtonElement | undefined = $state();
    let open        = $state(false);
    let panel_style = $state('');

    const selected = $derived(
        value === undefined  ? [] :
        Array.isArray(value) ? value :
        value                ? [value] : []
    );

    const all_items = $derived(groups.flatMap(g => g.items));

    const trigger_label = $derived(
        selected.length === 0 ? null :
        selected.length === 1 ? (all_items.find(i => i.value === selected[0])?.label ?? selected[0]) :
        `${selected.length} selected`
    );

    function toggle(e: MouseEvent) {
        e.stopPropagation();
        if (disabled) return;
        if (open) open = false;
        else {
            if (trigger_el) panel_style = popup_below(trigger_el.getBoundingClientRect(), 4, 200, true);
            open = true;
        }
    }

    function pick(item: ComboboxItem) {
        if (multiple) {
            const next = selected.includes(item.value)
                ? selected.filter(v => v !== item.value)
                : [...selected, item.value];
            value = next;
            onchange?.(next);
        } else {
            value = item.value;
            onchange?.(item.value);
            open = false;
        }
    }

</script>

<FormField {label} {helper} {error} {disabled} id={_uid}>
    <PickerTrigger id={_uid} bind:el={trigger_el} {open} error={!!error} {disabled} {label} placeholder={!trigger_label}
        controls="{_uid}-panel" onclick={toggle}>
        {trigger_label ?? placeholder ?? t('Select…')}
    </PickerTrigger>

    {#if open}
        <PickerPanel id="{_uid}-panel" anchor={trigger_el} style={panel_style} onclose={() => (open = false)}>
            <PickerList {groups} {selected} {multiple} search_placeholder={search_placeholder ?? t('Search…')} {onsearch} empty_label={empty_label ?? t('No results.')} aria_label={label} onpick={pick} />
        </PickerPanel>
    {/if}
</FormField>
