<!-- How a background picture is shown (docs/editors/window/backgrounds.md): its Dim and Blur. One
     pair of controls for every picture that has them: a level's background (`BackgroundFields`),
     an agent's chat background and a chat's own picture, each keeping its own. `oninput` has
     every value as it's dragged or typed, for a picture that's cheap to change (a level's, a
     dashboard's draft); `onchange` has it once it settles, so a drag is one request and one undo
     step (an agent's, a chat's). -->
<script lang="ts">

    import NumberField from '#lib/components/NumberField.svelte';
    import { MAX_BLUR, MAX_DIM } from './picture-look.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        dim:       number;
        blur:      number;
        /** No picture to show them on. */
        disabled?: boolean;
        /** Side panels; a page-wide form leaves it off (labels above, side by side). */
        compact?:  boolean;
        oninput?:  (changes: Changes) => void;
        onchange?: (changes: Changes) => void;
    }

    type Changes = { dim?: number; blur?: number };

    let { dim, blur, disabled = false, compact = true, oninput, onchange }: Props = $props();

    // What's been dragged to but not yet given to `onchange`, shown meanwhile.
    let draft: Changes = $state({});
    let timer: ReturnType<typeof setTimeout> | undefined;

    function set(k: 'dim' | 'blur', v: number) {
        const value = Math.round(v);
        if (value === (draft[k] ?? (k === 'dim' ? dim : blur))) return;
        oninput?.({ [k]: value });
        if (!onchange) return;
        draft = { ...draft, [k]: value };
        clearTimeout(timer);
        timer = setTimeout(settle, 500);
    }

    function settle() {
        const changes: Changes = {};
        if (draft.dim !== undefined && draft.dim !== dim) changes.dim = draft.dim;
        if (draft.blur !== undefined && draft.blur !== blur) changes.blur = draft.blur;
        draft = {};
        if (Object.keys(changes).length) onchange?.(changes);
    }

    // Leaving the panel mid-drag still saves it.
    $effect(() => () => {
        if (timer === undefined) return;
        clearTimeout(timer);
        settle();
    });

</script>

<div class="pf" class:is-compact={compact}>
    <NumberField {compact} slider integer label={t('Dim (%)')} min={0} max={MAX_DIM} {disabled} value={draft.dim ?? dim} onchange={(v) => set('dim', v)} />
    <NumberField {compact} slider integer label={t('Blur (px)')} min={0} max={MAX_BLUR} {disabled} value={draft.blur ?? blur} onchange={(v) => set('blur', v)} />
</div>

<style>

    .pf {
        display:               grid;
        grid-template-columns: 1fr 1fr;
        gap:                   var(--space-sm);
    }

    .pf.is-compact {
        grid-template-columns: 1fr;
        gap:                   var(--space-xs);
    }

</style>
