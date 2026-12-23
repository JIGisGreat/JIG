<!-- The microphone button beside a text field (docs/editors/window/status-bar.md#dictation): click
     to dictate into the field, click again to stop, red with the time recorded while it listens
     into that field, busy while the whole recording is heard again. Pressing it doesn't take the
     caret, so the field keeps it (a task's notes close when they lose it). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { fmt_time } from '#lib/utils/fmt_time.ts';
    import Button from '#lib/components/Button.svelte';
    import { dictatable, dictating, dictation, toggleDictation } from './dictating.svelte.ts';
    import { microphoneAllowed } from './dictation.svelte.ts';

    interface Props {
        /** The field it dictates into, found when it's pressed. */
        field:     () => Element | null | undefined;
        disabled?: boolean;
    }

    let { field, disabled = false }: Props = $props();

    // Whether the window's dictation is writing into this button's field.
    const mine = $derived(!!dictating.field && dictating.field === dictatable(field()));

    // Browsers give the microphone only to a secure page (localhost or HTTPS): elsewhere, as on a
    // phone reaching JIG by its address on the network, it says so, and pressed says it again.
    const allowed = microphoneAllowed();

</script>

<div class="dictate" role="presentation" onmousedown={(e) => e.preventDefault()}>
    {#if mine && dictation.phase === 'listening'}
        <Button size="xs" compact variant="danger" icon="lucide:mic" aria_label={t('Stop Dictating')} tooltip={tip('Stop dictating: your words are heard once more, whole, and settled (Ctrl+Shift+Space)')} onclick={() => void toggleDictation()}>{fmt_time(dictation.seconds)}</Button>
    {:else}
        <Button size="xs" compact variant="ghost" icon={allowed ? 'lucide:mic' : 'lucide:mic-off'} aria_label={t('Dictate')}
            tooltip={allowed ? tip('Dictate: speak, and your words are written as you go (Ctrl+Shift+Space)') : tip('Dictating needs a secure page: open JIG at localhost or over HTTPS')} loading={mine} disabled={disabled || (dictation.on && !mine)} onclick={() => void toggleDictation(field() ?? null)} />
    {/if}
</div>

<style>

    .dictate { display: contents; }

</style>
