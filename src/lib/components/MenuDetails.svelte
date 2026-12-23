<!-- The details panel of a MegaMenu (Add Workspace, an area's Editor Type, a data-block
     selector's browser): the item pointed at, its `picture` (an image's), its icon, name and place
     over its `facts` (a browser's kind, catalogue and last saved) and `description`, as the node editor's Add menu's
     details (AddMenuDetails) are; `none` while nothing is. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import type { PopupMenuItem } from '#lib/components/popup-menu.ts';

    interface Props {
        item: PopupMenuItem | null;
        /** Where it is in the menu ("Editor › Build"). */
        path: string;
        none: string;
        /** What's known of it, a name and value a line, in the language shown. */
        facts?: { label: string; value: string }[];
        /** Its picture's address: shown over the rest, fitted inside the panel's width. */
        picture?: string;
    }

    let { item, path, none, facts = [], picture }: Props = $props();

    /** A picture that couldn't be read leaves its place empty rather than broken. */
    let failed = $state<string | null>(null);

</script>

{#if item}
    <div class="md">
        {#if picture && failed !== picture}
            <div class="md-picture"><img src={picture} alt={item.label} onerror={() => (failed = picture ?? null)} /></div>
        {/if}
        <div class="md-head">
            {#if item.icon}<div class="md-icon"><Icon icon={item.icon} size="1rem" colour="currentColor" /></div>{/if}
            <div class="md-names">
                <div class="md-label">{item.label}</div>
                {#if path}<div class="md-path">{path}</div>{/if}
            </div>
        </div>
        {#if facts.length}
            <div class="md-facts">
                {#each facts as f (f.label)}
                    <div class="md-fact-label">{f.label}</div>
                    <div class="md-fact-value">{f.value}</div>
                {/each}
            </div>
        {/if}
        {#if item.description}<div class="md-text">{item.description}</div>{/if}
    </div>
{:else}
    <div class="md-none">{none}</div>
{/if}

<style>

    .md {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .md-picture {
        display:         flex;
        align-items:     center;
        justify-content: center;
        block-size:      10rem;
    }

    /* The picture alone, with its own rounded corners: no box behind it to disagree with them. */
    .md-picture img {
        max-inline-size: 100%;
        max-block-size:  100%;
        object-fit:      contain;
        border-radius:   var(--radius-md);
    }

    .md-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .md-icon {
        flex:            none;
        display:         flex;
        align-items:     center;
        justify-content: center;
        inline-size:     1.75rem;
        block-size:      1.75rem;
        border-radius:   var(--radius-md);
        border:          var(--border-width-md) solid var(--colour-border-default);
        background:      var(--colour-bg-base);
        color:           var(--colour-text-secondary);
    }

    .md-names { min-width: 0; }

    .md-label {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .md-path, .md-none { color: var(--colour-text-tertiary); }

    .md-text { color: var(--colour-text-secondary); }

    .md-facts {
        display:               grid;
        grid-template-columns: auto minmax(0, 1fr);
        gap:                   var(--space-3xs) var(--space-xs);
    }

    .md-fact-label { color: var(--colour-text-tertiary); }

    .md-fact-value { min-width: 0; overflow-wrap: anywhere; color: var(--colour-text-secondary); }

    .md-none { padding: var(--space-xs) 0; }

</style>
