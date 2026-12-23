<!-- The Contacts editor's sidebar (N, docs/editors/contacts.md#layout): the selected contact's
     fields (`ContactForm`), each saved through the ContactsView as it's changed. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import ContactForm from './ContactForm.svelte';
    import type { ContactsView } from './contacts-view.svelte.ts';

    interface Props {
        cv: ContactsView;
    }

    let { cv }: Props = $props();

    const c = $derived(cv.detail && cv.detail.id === cv.space.selected ? cv.detail : undefined);

</script>

{#if c}
    {#key c.id}<ContactForm {c} onsave={(fields, name) => void cv.change(c, fields, name)} />{/key}
{:else}
    <div class="cs-empty">{cv.space.selected ? '' : t('Select a contact to see its details.')}</div>
{/if}

<style>

    .cs-empty {
        padding:   var(--space-sm);
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

</style>
