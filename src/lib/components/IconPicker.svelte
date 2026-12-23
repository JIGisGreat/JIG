<!-- Picks an icon: a button showing the current one that opens a search field over tabs, the
     caller's suggestions first and then the whole of Lucide by its categories and Stash
     (icon-tabs.ts). The search looks in every tab. Typing a full Iconify name ("lucide:rocket")
     that isn't offered offers it too. `inline` shows the panel without the button, for a dialog of
     its own; `onopen` makes the button open one (app/IconField.svelte, with a colour). -->
<script lang="ts">

    import Button from './Button.svelte';
    import CompactLabel from './CompactLabel.svelte';
    import Icon from './Icon.svelte';
    import IconGrid from './IconGrid.svelte';
    import { iconTabs, type IconTab } from './icon-tabs.ts';

    import { untrack } from 'svelte';
    import { ranked } from '#lib/utils/search.ts';
    import Popover from './Popover.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The icon chosen (an Iconify name), or empty for none. */
        value?:       string;
        /** Suggested icons, the first tab; every icon is offered after them. */
        icons?:       string[];
        label?:       string;
        aria_label?:  string;
        /** Shown when nothing is chosen. */
        placeholder?: string;
        /** One row, the label inside on the left (Blender-style). */
        compact?:     boolean;
        disabled?:    boolean;
        /** The search and grid in place, without the button. */
        inline?:      boolean;
        /** A button at the panel's foot that picks no icon (empty), named so ("No Icon",
            "Default Icon"); a dialog of its own (`inline`) gives its own. */
        none?:        string;
        /** The icon's colour on the button, as CSS. */
        colour?:      string;
        /** The button opens this instead of the pop-over: a dialog of the caller's. */
        onopen?:      () => void;
        onchange?:    (icon: string) => void;
    }

    let {
        value       = '',
        icons       = [],
        label,
        aria_label,
        placeholder = 'lucide:circle-dashed',
        compact     = false,
        disabled    = false,
        inline      = false,
        none,
        colour      = 'currentColor',
        onopen,
        onchange,
    }: Props = $props();

    let open = $state(false);
    let query = $state('');
    let loaded = $state<IconTab[]>([]);
    let tab = $state('');

    const tabs = $derived<IconTab[]>([
        ...(icons.length ? [{ value: 'suggested', label: t('Suggested'), icons }] : []),
        ...loaded
    ]);

    // The tabs load the first time the panel shows, and it opens on the chosen icon's: the one
    // chosen as it opened, since the field that gave it may be gone by the time they come (H82).
    $effect(() => {
        if (!(open || inline) || loaded.length) return;
        const chosen = untrack(() => (value && !icons.includes(value) ? value : ''));
        iconTabs().then((t) => {
            loaded = t;
            if (!tab && chosen) tab = t.find((x) => x.icons.includes(chosen))?.value ?? '';
        });
    });

    const current = $derived(tabs.find((t) => t.value === tab) ?? tabs[0]);
    // Every icon once, the suggestions first: a name twice would stop the grid drawing.
    const every = $derived([...new Set(tabs.flatMap((t) => t.icons))]);

    const shown = $derived.by(() => {
        const q = query.trim().toLowerCase();
        if (!q) return current?.icons ?? [];
        const list = ranked(every, q, (i) => [name(i), i]);
        // A full name typed in that isn't offered: offer it.
        return /^[a-z0-9-]+:[a-z0-9-]+$/.test(q) && !list.includes(q) ? [q, ...list] : list;
    });

    function pick(icon: string) {
        open = false;
        query = '';
        onchange?.(icon);
    }

    // Up and Down move between tabs, as a vertical tab list does.
    function tabKey(e: KeyboardEvent, i: number) {
        const step = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0;
        if (!step) return;
        e.preventDefault();
        const next = tabs[(i + step + tabs.length) % tabs.length];
        tab = next.value;
        (e.currentTarget as HTMLElement).parentElement?.querySelector<HTMLElement>(`[data-tab="${next.value}"]`)?.focus();
    }

    const name = (icon: string) => icon.split(':').pop()?.replace(/-/g, ' ') ?? icon;

</script>

{#snippet grid()}
    <div class="ip-panel win-chrome">
        <!-- svelte-ignore a11y_autofocus -->
        <input
            class="ip-search"
            type="search"
            placeholder={t('Search every icon, or a name such as lucide:rocket')}
            aria-label={t('Search icons')}
            autofocus
            bind:value={query}
            onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter' && shown.length) pick(shown[0]); }}
        />
        <div class="ip-body">
            <div class="ip-tabs" role="tablist" aria-orientation="vertical" aria-label={t('Icon categories')}>
                {#each tabs as t, i (t.value)}
                    {@const active = !query.trim() && t.value === current?.value}
                    <button
                        type="button"
                        class="ip-tab"
                        class:is-active={active}
                        role="tab"
                        aria-selected={active}
                        tabindex={t.value === current?.value ? 0 : -1}
                        data-tab={t.value}
                        onclick={() => { tab = t.value; query = ''; }}
                        onkeydown={(e) => tabKey(e, i)}
                    >{t.label}</button>
                {/each}
            </div>
            <IconGrid icons={shown} {value} onpick={pick} />
        </div>
        {#if none && !inline}
            <div class="ip-foot">
                <Button size="sm" variant="outline" icon="lucide:circle-off" disabled={!value} onclick={() => pick('')}>{none}</Button>
            </div>
        {/if}
    </div>
{/snippet}

{#snippet button()}
    <button
        type="button"
        class="ip-trigger"
        {disabled}
        aria-label={aria_label ?? label ?? t('Icon')}
        data-tooltip={value ? tip('Icon: {name}', { name: name(value) }) : tip('No icon')}
        onclick={onopen}
    >
        {#if label && compact}<CompactLabel text={label} fill />{/if}
        <Icon icon={value || placeholder} size="1.1em" colour={value || colour !== 'currentColor' ? colour : 'var(--colour-text-tertiary)'} />
    </button>
{/snippet}

{#if inline}
    {@render grid()}
{:else}
    <div class="ip" class:is-compact={compact}>
        {#if label && !compact}<div class="ip-label">{label}</div>{/if}
        {#if onopen}
            {@render button()}
        {:else}
            <Popover bind:open width="min(34rem, calc(100vw - 2rem))" onclose={() => (query = '')}>
                {#snippet trigger()}{@render button()}{/snippet}
                {@render grid()}
            </Popover>
        {/if}
    </div>
{/if}

<style>

    .ip {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    /* As TextField's and Select's labels. */
    .ip-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    .ip-trigger {
        display:         inline-flex;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-xs);
        min-width:       2.5rem;
        height:          2.5rem;
        padding:         0 var(--space-sm);
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   var(--radius-xl);
        background:      var(--colour-bg-surface);
        color:           var(--colour-text-primary);
        cursor:          pointer;
    }

    .ip-trigger:hover:not(:disabled) { background: var(--colour-state-hover); }
    .ip-trigger:focus-visible        { box-shadow: var(--shadow-focus-ring); outline: none; }
    .ip-trigger:disabled             { opacity: 0.5; cursor: not-allowed; }

    /* Compact: one row, the label inside on the left. */
    .is-compact .ip-trigger {
        justify-content: space-between;
        width:           100%;
        height:          var(--control-compact-height);
        padding:         0 var(--control-compact-padding);
        border:          none;
        border-radius:   var(--control-compact-radius);
        background:      var(--control-compact-bg);
        font-size:       var(--control-compact-font-size);
    }

    .is-compact .ip-trigger:hover:not(:disabled) { background: var(--control-compact-bg-hover); }

    .is-compact :global(.popover-root) { display: flex; }

    .ip-panel {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        font-family:    var(--font-family-body);
    }

    .ip-foot {
        display:         flex;
        justify-content: flex-end;
        padding-top:     var(--space-xs);
        border-top:      var(--border-width-sm) solid var(--colour-border-default);
    }

    .ip-search {
        height:        var(--control-compact-height, 1.75rem);
        padding:       0 var(--space-xs);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-lg);
        background:    var(--colour-bg-base);
        color:         var(--colour-text-primary);
        font-size:     var(--font-size-xs);
    }

    .ip-search:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .ip-body {
        display:               grid;
        grid-template-columns: 9rem 1fr;
        gap:                   var(--space-xs);
    }

    .ip-tabs {
        display:        flex;
        flex-direction: column;
        height:         20rem;
        overflow-y:     auto;
    }

    .ip-tab {
        flex:          none;
        padding:       var(--space-3xs) var(--space-xs);
        border:        none;
        border-radius: var(--radius-md);
        background:    transparent;
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-xs);
        text-align:    start;
        cursor:        pointer;
    }

    .ip-tab:hover         { background: var(--colour-state-hover); color: var(--colour-text-primary); }
    .ip-tab:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }
    .ip-tab.is-active     { background: var(--colour-primary-subtle); color: var(--colour-primary); }

</style>
