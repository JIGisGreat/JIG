<!-- A file's fingerprint in the Import dialog, with a field to paste the one its sender gave and
     the engine's answer under it (docs/library/sharing/signing.md#fingerprints): the same file, not
     the same file, or not a fingerprint. A match never says the file is safe. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { copyFingerprint } from './exports.svelte.ts';
    import { compareFingerprint, type Compared } from './sharing.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        fingerprint: string;
    }

    let { fingerprint }: Props = $props();

    let pasted = $state('');
    let compared = $state<Compared>('');
    let asked = 0;

    // Answered as it's typed or pasted, the last answer winning.
    $effect(() => {
        const text = pasted;
        const mine = ++asked;
        if (!text.trim()) {
            compared = '';
            return;
        }
        const timer = setTimeout(async () => {
            const answer = await compareFingerprint(fingerprint, text);
            if (mine === asked) compared = answer;
        }, 150);
        return () => clearTimeout(timer);
    });

    const ANSWER: Record<Exclude<Compared, ''>, { icon: string; text: () => string }> = {
        match: {
            icon: 'lucide:circle-check',
            text: () => t("They match: it's the same file the sender fingerprinted. That doesn't make it safe: import only from people you trust. And a fingerprint from the same place as the file proves nothing, since whoever changed one could change the other.")
        },
        different: {
            icon: 'lucide:circle-x',
            text: () => t("They don't match: this isn't the file that fingerprint was made from.")
        },
        invalid: {
            icon: 'lucide:circle-help',
            text: () => t("That isn't a fingerprint: a SHA-256 is 64 letters and digits, 0 to 9 and a to f.")
        }
    };

</script>

<div class="fc">
    <div class="fc-heading">{t('Fingerprint (SHA-256)')}</div>
    <div class="fc-print">
        <div class="fc-mono">{fingerprint}</div>
        <Button size="xs" compact variant="ghost" icon="lucide:copy" aria_label={t('Copy the fingerprint')} tooltip={tip('Copy')} onclick={() => copyFingerprint(fingerprint)} />
    </div>
    <TextField compact bind:value={pasted} placeholder={t('Paste the fingerprint its sender gave, to compare')} aria_label={t('The fingerprint its sender gave')} autocomplete="off" />
    {#if compared}
        {@const a = ANSWER[compared]}
        <div class="fc-answer fc-answer--{compared}">
            <Icon icon={a.icon} size="1rem" />
            <span>{a.text()}</span>
        </div>
    {:else}
        <div class="fc-muted">{t('The same fingerprint means the same file.')}</div>

    {/if}
</div>

<style>

    .fc {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .fc-heading {
        margin-top:  var(--space-2xs);
        font-weight: var(--font-weight-semibold);
    }

    .fc-print {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .fc-mono {
        flex:          1;
        min-width:     0;
        overflow-wrap: anywhere;
        font-family:   var(--font-family-mono);
        font-size:     var(--font-size-xs);
        color:         var(--colour-text-primary);
    }

    .fc-answer {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-xs);
    }

    .fc-answer > :global(:first-child) { flex-shrink: 0; margin-top: 0.1em; }

    .fc-answer--match { color: var(--colour-feedback-success-text, var(--colour-feedback-success)); }
    .fc-answer--different { color: var(--colour-feedback-error-text, var(--colour-feedback-error)); }
    .fc-answer--invalid,
    .fc-muted { color: var(--colour-text-secondary); }

</style>
