<!-- A Slot (docs/library/sites/building-a-site.md#slots): in a Web Template, where a Page's own
     components, or a post's Body, go. Where the template is drawn around a page it's what fills it
     (./slot-fill.ts); in the template itself, a dashed place with its name; anywhere else, nothing
     outside Edit mode, as only a web template's slots are filled. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { getContext } from 'svelte';
    import Icon from '#lib/components/Icon.svelte';
    import type { LayoutComponent } from './layout-types.ts';
    import type { WidgetInstance } from './instance.svelte.ts';
    import { SLOT_FILL, type SlotFill } from './slot-fill.ts';
    import { slotKey, slotName } from './slots.ts';

    interface Props {
        inst: WidgetInstance;
        c:    LayoutComponent;
        edit: boolean;
    }

    let { inst, c, edit }: Props = $props();

    const host = getContext<SlotFill | undefined>(SLOT_FILL);
    const name = $derived(slotName(c));
    const filled = $derived(!!host && host.fills(inst));
    const template = $derived(inst.def?.type === 'web_template');

</script>

{#if filled && host}
    <div class="sw-fill" data-slot={slotKey(name)} style={host.pad?.(inst) ?? ''}>{@render host.fill(inst, slotKey(name))}</div>
{:else if template || edit}
    <div class="sw-place">
        <Icon icon="lucide:square-dashed" size="1em" />
        <span class="sw-name" translate="no">{name}</span>
        <span class="sw-what">{template ? t('A page’s components go here') : t('Filled only in a web template')}</span>
    </div>
{/if}

<style>

    .sw-fill {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        min-width:      0;
    }

    .sw-place {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        min-height:    3rem;
        padding:       var(--space-xs) var(--space-sm);
        border:        var(--border-width-md) dashed color-mix(in srgb, var(--colour-accent) 60%, transparent);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-accent) 6%, transparent);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-xs);
    }

    .sw-name { font-weight: var(--font-weight-semibold); }

    .sw-what { color: var(--colour-text-tertiary); }

</style>
