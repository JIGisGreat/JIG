<script lang="ts">

    import Icon from './Icon.svelte';

    export interface SelectListItem {
        value:        string;
        label:        string;
        description?: string;
        prefix_icon?: string;
        suffix_icon?: string;
        tag?:         string;
    }

    interface Props {
        items:     SelectListItem[];
        type?:     'single' | 'multiple';
        value?:    string | string[];
        onchange?: (value: string | string[]) => void;
    }

    let {
        items,
        type    = 'single',
        value,
        onchange,
    }: Props = $props();

    /** The value given, until one is picked. */
    let selected = $derived<string | string[]>(value ?? (type === 'multiple' ? [] : ''));

    function is_selected(v: string): boolean {
        if (type === 'single') return selected === v;
        return Array.isArray(selected) && selected.includes(v);
    }

    function toggle(v: string) {
        if (type === 'single') {
            selected = v;
            onchange?.(v);
        } else {
            const arr = Array.isArray(selected) ? selected : [];
            selected  = arr.includes(v) ? arr.filter(x => x !== v) : [...arr, v];
            onchange?.(selected);
        }
    }

</script>

<div class="select-list" role="listbox" aria-multiselectable={type === 'multiple'}>

    {#each items as item}
        {@const active = is_selected(item.value)}
        <button
            class="select-item"
            class:selected={active}
            role="option"
            aria-selected={active}
            onclick={() => toggle(item.value)}
        >
            <div class="item-left" class:item-left-with-desc={!!item.description}>

                {#if item.prefix_icon}
                    <span class="prefix-icon" class:prefix-icon-active={active}>
                        <Icon icon={item.prefix_icon} size="1.5rem" colour="currentColor" />
                    </span>
                {/if}

                <div class="item-text">
                    <span class="item-label" class:item-label-active={active}>{item.label}</span>
                    {#if item.description}
                        <span class="item-desc" class:item-desc-active={active}>{item.description}</span>
                    {/if}
                </div>

            </div>

            {#if item.tag || item.suffix_icon}
                <div class="item-right">
                    {#if item.tag}
                        <span class="item-tag" class:item-tag-active={active}>{item.tag}</span>
                    {/if}
                    {#if item.suffix_icon}
                        <span class="suffix-icon" class:suffix-icon-active={active}>
                            <Icon icon={item.suffix_icon} size="1rem" colour="currentColor" />
                        </span>
                    {/if}
                </div>
            {/if}

        </button>
    {/each}

</div>

<style>

    .select-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        width:          100%;
    }

    /* ---- Item ---- */

    .select-item {
        all:           unset;
        box-sizing:    border-box;
        display:       flex;
        align-items:   center;
        justify-content: space-between;
        gap:           var(--space-sm);
        width:         100%;
        padding:       var(--space-md);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-xl);
        cursor:        pointer;
        transition:    border-color  var(--duration-fast) var(--ease-out),
                       background    var(--duration-fast) var(--ease-out),
                       box-shadow    var(--duration-fast) var(--ease-out);
        text-align:    start;
        user-select:   none;
    }

    .select-item:hover {
        border-color: var(--colour-accent);
        background:   var(--colour-state-hover);
    }

    .select-item.selected {
        border-color: var(--colour-accent);
        background:   color-mix(in srgb, var(--colour-accent) 6%, transparent);
        box-shadow:   0 0 0 1px var(--colour-accent);
    }

    /* ---- Left content ---- */

    .item-left {
        display:     flex;
        align-items: center;
        gap:         var(--space-md);
        flex:        1;
        min-width:   0;
    }

    .item-left-with-desc {
        align-items: flex-start;
    }

    .prefix-icon {
        flex-shrink: 0;
        display:     flex;
        align-items: center;
        color:       var(--colour-text-secondary);
        transition:  color var(--duration-fast) var(--ease-out);
    }

    .prefix-icon-active {
        color: var(--colour-text-primary);
    }

    .item-text {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      0;
    }

    .item-label {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        transition:  color var(--duration-fast) var(--ease-out);
        white-space: nowrap;
        overflow:    hidden;
        text-overflow: ellipsis;
    }

    .item-label-active {
        color: var(--colour-text-primary);
    }

    .item-desc {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-secondary);
        transition:  color var(--duration-fast) var(--ease-out);
    }

    .item-desc-active {
        color: var(--colour-text-primary);
    }

    /* ---- Right content ---- */

    .item-right {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        flex-shrink: 0;
    }

    .item-tag {
        display:       inline-flex;
        align-items:   center;
        padding:       var(--space-3xs) var(--space-xs);
        border-radius: var(--radius-pill);
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-2xs);
        font-weight:   var(--font-weight-semibold);
        background:    var(--colour-state-hover);
        color:         var(--colour-text-secondary);
        transition:    background var(--duration-fast) var(--ease-out),
                       color      var(--duration-fast) var(--ease-out);
    }

    .item-tag-active {
        background: color-mix(in srgb, var(--colour-accent) 14%, transparent);
        color:      var(--colour-accent);
    }

    .suffix-icon {
        display:    flex;
        align-items: center;
        color:      var(--colour-text-secondary);
        transition: color var(--duration-fast) var(--ease-out);
    }

    .suffix-icon-active {
        color: var(--colour-text-primary);
    }

</style>
