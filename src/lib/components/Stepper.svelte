<script lang="ts">

    import type { Snippet } from 'svelte';
    import Icon from './Icon.svelte';

    export interface StepDef {
        label:        string;
        step_name?:   string;
        description?: string;
        status:       'completed' | 'current' | 'pending';
        right?:       Snippet;
    }

    interface Props {
        steps: StepDef[];
        /** Each step a button that picks it (a widget's Stepper): its index. */
        onpick?: (index: number) => void;
    }

    let { steps, onpick }: Props = $props();

    const icon: Record<StepDef['status'], string> = {
        completed: 'lucide:check-circle-2',
        current:   'lucide:circle-dot',
        pending:   'lucide:circle',
    };

    const icon_colour: Record<StepDef['status'], string> = {
        completed: 'var(--colour-feedback-success)',
        current:   'var(--colour-accent)',
        pending:   'var(--colour-border-strong)',
    };

</script>

<div class="stepper">

    {#each steps as step, i}
        {@const is_last   = i === steps.length - 1}
        {@const only_one  = steps.length === 1}

        <div class="step">

            <div class="step-indicator">
                {#if onpick}
                    <button type="button" class="step-pick" aria-label={step.label} aria-current={step.status === 'current' ? 'step' : undefined} onclick={() => onpick(i)}></button>
                {/if}
                <span class="step-icon">
                    <Icon
                        icon={icon[step.status]}
                        size="1.5rem"
                        colour={icon_colour[step.status]}
                    />
                </span>
                {#if !is_last}
                    <div class="step-line"></div>
                {:else if only_one}
                    <div class="step-line step-line-fade"></div>
                {/if}
            </div>

            <div class="step-body">

                <div class="step-header">
                    <div class="step-text">
                        {#if step.step_name}
                            <span class="step-name">{step.step_name}</span>
                        {/if}
                        <span class="step-label" class:step-label-active={step.status === 'current'}>{step.label}</span>
                        {#if step.description}
                            <span class="step-desc">{step.description}</span>
                        {/if}
                    </div>
                    {#if step.right}
                        <div class="step-right">
                            {@render step.right()}
                        </div>
                    {/if}
                </div>

            </div>

        </div>

    {/each}

</div>

<style>

    .stepper {
        display:        flex;
        flex-direction: column;
        width:          100%;
    }

    /* ---- Step row ---- */

    .step {
        position: relative;
        display:  flex;
        gap:      var(--space-md);
    }

    /* Picking a step: the whole row, over what it draws. */
    .step-pick {
        all:           unset;
        position:      absolute;
        inset:         0;
        cursor:        pointer;
        border-radius: var(--radius-sm);
        z-index:       var(--z-raised);
    }

    .step-pick:hover          { background: color-mix(in srgb, var(--colour-text-primary) 5%, transparent); }
    .step-pick:focus-visible  { box-shadow: var(--shadow-focus-ring); }

    /* ---- Left column: icon + connector ---- */

    .step-indicator {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        flex-shrink:    0;
        width:          1.5rem;
    }

    .step-icon {
        display:    flex;
        align-items: center;
        flex-shrink: 0;
        line-height: 1;
    }

    .step-line {
        flex:       1;
        width:      1px;
        min-height: var(--space-md);
        background: var(--colour-border-default);
        margin:     var(--space-2xs) 0;
    }

    .step-line-fade {
        background: linear-gradient(to bottom, var(--colour-border-default), transparent);
    }

    /* ---- Right column: content ---- */

    .step-body {
        flex:            1;
        padding-bottom:  var(--space-lg);
        min-width:       0;
    }

    .step-header {
        display:     flex;
        align-items: flex-start;
        justify-content: space-between;
        gap:         var(--space-md);
        padding-top: var(--space-3xs);
    }

    .step-text {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      0;
    }

    .step-name {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-2xs);
        font-weight: var(--font-weight-normal);
        color:       var(--colour-text-secondary);
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    .step-label {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
    }

    .step-label-active {
        color: var(--colour-text-primary);
    }

    .step-desc {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-secondary);
    }

    .step-right {
        flex-shrink: 0;
    }

</style>
