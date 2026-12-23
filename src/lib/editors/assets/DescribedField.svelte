<!-- A description field with Draft Description in its corner
     (docs/library/assets.md#drafting-a-description): the button runs Describe Asset over the
     asset and hands the draft to `onresult`, which changes the field as typing would, so undo
     takes it back. Without `describe`, the field alone. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { Describe } from './asset-target.ts';
    import { draftDescription, drafting } from './describe.svelte.ts';

    interface Props {
        describe?: Describe;
        disabled?: boolean;
        onresult:  (description: string) => void;
        /** The field. */
        children:  Snippet;
    }

    let { describe, disabled = false, onresult, children }: Props = $props();

    const busy = $derived(!!describe?.key && !!drafting[describe.key]);

    async function go() {
        if (!describe?.key) return;
        const text = await draftDescription(describe.key, describe.name, describe.draft?.());
        if (text) onresult(text);
    }

</script>

<div class="df">
    {@render children()}
    {#if describe}
        <div class="df-button">
            <Button
                size="sm"
                compact
                variant="ghost"
                icon="lucide:sparkles"
                aria_label={t('Draft Description')}
                tooltip={tip('Draft Description: the Describe Asset workflow writes one from what it is. Change that workflow to change how.')}
                loading={busy}
                disabled={disabled || !describe.key || busy}
                onclick={go}
            />
        </div>
    {/if}
</div>

<style>

    .df { position: relative; }

    .df-button {
        position: absolute;
        top:      0;
        inset-inline-end:    0;
        z-index:  var(--z-raised);
    }

</style>
