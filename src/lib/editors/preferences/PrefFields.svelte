<!-- A column of regular fields on a Preferences page, as wide as a field reads well
     (docs/editors/preferences/layout.md#layout). A line saying what the field before it does is a
     FieldHint, kept close under it. -->
<script lang="ts">

    import type { Snippet } from 'svelte';

    interface Props {
        /** For fields that hold an address or a sentence. */
        wide?:     boolean;
        children?: Snippet;
    }

    let { wide = false, children }: Props = $props();

</script>

<div class="pfs" class:is-wide={wide}>{@render children?.()}</div>

<style>

    .pfs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        max-width:      20rem;
    }

    .pfs.is-wide { max-width: 28rem; }

    /* Close under the field it's about. */
    .pfs > :global(.fh-root) { margin-top: calc(-1 * var(--space-2xs)); }

</style>
