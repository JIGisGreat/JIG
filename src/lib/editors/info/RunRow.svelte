<!-- A run in a page's list of them, the Task editor's and the Event editor's: the arrow that opens
     what each node did (`RunActivity`), how it ended, the row's own content, and what goes under
     it (an error, what it changed). A row with no run to open keeps the arrow's space. -->
<script lang="ts">

    import type { Snippet } from 'svelte';

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import Icon from '#lib/components/Icon.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { runState } from '#lib/editors/tasks/task-work.ts';
    import RunActivity from './RunActivity.svelte';

    interface Props {
        /** The run's id, when it can be opened. */
        run:      string | null;
        status?:  string;
        children: Snippet;
        below?:   Snippet;
    }

    let { run, status, children, below }: Props = $props();

    let open = $state(false);
    const st = $derived(runState(status));
    const label = $derived(open ? t('Hide what each node did') : t('Show what each node did'));

</script>

<div class="rr">
    <div class="rr-row">
        {#if run}
            <button type="button" class="rr-toggle" aria-expanded={open} aria-label={label} data-tooltip={label} onclick={() => (open = !open)}>
                <TreeArrow {open} />
            </button>
        {:else}
            <div class="rr-toggle"><TreeArrow open={false} leaf /></div>
        {/if}
        <div class="rr-icon" role="img" aria-label={st.label} data-tooltip={st.label}><Icon icon={st.icon} size="0.9rem" colour={st.colour} /></div>
        {@render children()}
    </div>
    {@render below?.()}
    {#if run && open}<div class="rr-activity"><RunActivity {run} /></div>{/if}
</div>

<style>

    .rr {
        display:        flex;
        flex-direction: column;
    }

    .rr-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-height:  var(--control-compact-height);
    }

    .rr-toggle {
        all:             unset;
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
        width:           var(--control-compact-height);
        height:          var(--control-compact-height);
        border-radius:   var(--radius-sm);
        color:           var(--colour-text-tertiary);
    }

    button.rr-toggle { cursor: pointer; }
    button.rr-toggle:hover { color: var(--colour-text-primary); background: var(--colour-state-hover); }
    button.rr-toggle:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .rr-icon { display: flex; }
    .rr-activity { padding-inline-start: var(--space-lg); }

</style>
