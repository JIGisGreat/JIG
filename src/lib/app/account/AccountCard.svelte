<!-- The frame setup and sign-in share: JIG's word mark, big and centred, atop a card in the middle of a page of its own
     (docs/architecture/sign-in/README.md), over the sign-in screen's background when one is set
     (docs/architecture/sign-in/signing-in.md#what-shows-before-signing-in). -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import JigMark from '../JigMark.svelte';
    import SignInBackdrop from './SignInBackdrop.svelte';

    interface Props {
        title:     string;
        /** Under the title: what this step asks for. */
        lead?:     string;
        wide?:     boolean;
        children?: Snippet;
    }

    let {
        title,
        lead,
        wide     = false,
        children,
    }: Props = $props();

</script>

<div class="ac">
    <SignInBackdrop />
    <div class="ac-card" class:ac-wide={wide} role="group" aria-labelledby="ac-title">
        <div class="ac-name"><JigMark height="4.5rem" aria_label="JIG" /></div>
        <h1 id="ac-title" class="ac-title">{title}</h1>
        {#if lead}<div class="ac-lead">{lead}</div>{/if}
        {@render children?.()}
    </div>
</div>

<style>

    .ac {
        position:        fixed;
        inset:           0;
        display:         flex;
        align-items:     center;
        justify-content: center;
        padding:         var(--space-md);
        overflow:        auto;
        background:      var(--colour-bg-base);
        font-family:     var(--font-family-body);
        color:           var(--colour-text-primary);
    }

    .ac-card {
        position:       relative;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        width:          min(26rem, 100%);
        margin:         auto;
        padding:        var(--space-xl);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-xl);
        background:     var(--colour-bg-surface);
        box-shadow:     var(--shadow-md);
    }

    .ac-wide { width: min(34rem, 100%); }

    .ac-name {
        display:         flex;
        justify-content: center;
        padding-block:   var(--space-sm) var(--space-md);
    }

    .ac-title {
        margin:      0;
        font-size:   var(--font-size-xl);
        font-weight: var(--font-weight-semibold);
        line-height: 1.2;
    }

    .ac-lead {
        color:       var(--colour-text-secondary);
        line-height: 1.5;
    }

</style>
