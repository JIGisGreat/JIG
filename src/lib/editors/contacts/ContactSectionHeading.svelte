<!-- A section's heading in the Contacts editor's list and cards (docs/editors/contacts.md#grouped-and-as-cards):
     its letter, organization or address book and how many it holds; clicked, it closes or opens. -->
<script lang="ts">

    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import type { ContactsView } from './contacts-view.svelte.ts';
    import type { Section } from './contact-sections.ts';
    import { locale } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        cv:      ContactsView;
        section: Section<unknown>;
    }

    let { cv, section }: Props = $props();

    const open = $derived(!(cv.space.closed ?? []).includes(section.key));

</script>

<button type="button" class="cs" data-section={section.key} aria-expanded={open} onclick={() => cv.fold(section.key)}>
    <TreeArrow {open} />
    <div class="cs-label" translate="no">{section.label}</div>
    <div class="cs-count">{section.items.length.toLocaleString(locale())}</div>
</button>

<style>

    .cs {
        all:           unset;
        box-sizing:    border-box;
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        width:         100%;
        margin-top:    var(--space-xs);
        padding:       var(--space-2xs) var(--space-sm);
        border-bottom: 1px solid var(--colour-border-default);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-semibold);
        cursor:        pointer;
    }

    .cs:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .cs-label {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .cs-count {
        color:                var(--colour-text-tertiary);
        font-weight:          var(--font-weight-regular);
        font-variant-numeric: tabular-nums;
    }

</style>
