<!-- Per Editor: a list of the editor types picks one, a button clears what it sets, and its own
     settings are indented under it with a line at their left
     (docs/editors/preferences/layout.md#layout). Interface's Editors and Themes' Background. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import type { Snippet } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import { KIND_LIST } from '#lib/app/editors.ts';
    import type { EditorType } from '#lib/app/layout.svelte.ts';

    interface Props {
        value:     EditorType;
        /** Whether a kind sets anything of its own, which the list says. */
        own:       (type: EditorType) => boolean;
        /** What the list says of a kind that does ("Has its own settings"). */
        own_text:  string;
        /** The button that clears the chosen kind's ("Reset to Default"). */
        reset:     string;
        onreset:   () => void;
        onchange:  (type: EditorType) => void;
        children?: Snippet;
    }

    let { value, own, own_text, reset, onreset, onchange, children }: Props = $props();

    const kinds = $derived(KIND_LIST.map((e) => ({ value: e.type, label: e.label, description: own(e.type) ? own_text : undefined })));

</script>

<div class="pk-pick">
    <Select aria_label={t('Editor')} options={kinds} {value} onchange={(o) => o && onchange(o.value as EditorType)} />
    {#if own(value)}
        <Button variant="ghost" onclick={onreset}>{reset}</Button>
    {/if}
</div>
<div class="pk-kind">{@render children?.()}</div>

<style>

    .pk-pick {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
        max-width:   32rem;
    }

    .pk-pick > :global(:first-child) { flex: 0 1 20rem; }

    /* The kind's own settings, under the list that picks it. */
    .pk-kind {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        margin-top:     var(--space-xs);
        padding-inline-start:   var(--space-md);
        border-inline-start:    var(--border-width-sm) solid var(--colour-border-default);
    }

    .pk-kind :global(.pref-kind-title) {
        margin-top:  var(--space-xs);
        font-weight: var(--font-weight-medium);
        color:       var(--colour-text-secondary);
    }

    .pk-kind :global(.pref-kind-title:first-child) { margin-top: 0; }

</style>
