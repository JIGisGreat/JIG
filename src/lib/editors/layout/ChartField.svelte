<!-- A Chart's chart written by hand (docs/graph/charts.md#in-a-widget), in a binding's place for a
     value typed: Start From, a starting point for each common kind (./chart-starts.ts), and the
     option as JSON, kept each time it parses as an object. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import CodeEditor from '#lib/components/CodeEditor.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { CHART_STARTS } from './chart-starts.ts';

    interface Props {
        label:   string;
        value:   unknown;
        /** Typed: saved once typing settles. */
        ontype:  (v: unknown) => void;
        /** A starting point chosen: saved at once. */
        onstart: (v: unknown) => void;
    }

    let { label, value, ontype, onstart }: Props = $props();

    const pretty = (v: unknown) => JSON.stringify(v ?? {}, null, 2);
    const isObject = (v: unknown) => !!v && typeof v === 'object' && !Array.isArray(v);

    let text = $state('');
    let wrong = $state(false);

    /** Whether the text is already this value, so what's typed isn't written over as it's saved. */
    function holds(shown: string): boolean {
        try {
            return pretty(JSON.parse(text)) === shown;
        } catch {
            return false;
        }
    }

    // The value from elsewhere (a starting point, undo) shown, unless it's what's typed.
    $effect(() => {
        const shown = pretty(value);
        untrack(() => {
            if (!holds(shown)) {
                text = shown;
                wrong = false;
            }
        });
    });

    function typed(next: string): void {
        text = next;
        try {
            const parsed: unknown = JSON.parse(next);
            wrong = !isObject(parsed);
            if (!wrong) ontype(parsed);
        } catch {
            wrong = true;
        }
    }

    const starts = (): MenuButtonItem[] =>
        CHART_STARTS.map((s) => ({ id: s.id, label: s.label, icon: s.icon, onclick: () => onstart(JSON.parse(JSON.stringify(s.option))) }));

</script>

<div class="cf">
    <MenuButton size="xs" compact icon="lucide:layout-template" label={t('Start From')} heading={t('Start From')} items={starts} />
    <div class="cf-code">
        <CodeEditor compact language="json" line_numbers={false} wrap value={text} onchange={typed} aria_label={label} />
    </div>
    {#if wrong}
        <div class="cf-note">{t('Not kept until it’s an object of ECharts options, in JSON.')}</div>
    {/if}
</div>

<style>

    .cf {
        display:        flex;
        flex-direction: column;
        align-items:    flex-start;
        gap:            var(--space-3xs);
        min-inline-size: 0;
    }

    .cf-code {
        position:    relative;
        display:     flex;
        inline-size: 100%;
        block-size:  16rem;
        border:      var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        overflow:    hidden;
    }

    .cf-note {
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

</style>
