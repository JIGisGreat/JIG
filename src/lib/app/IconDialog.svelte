<!-- The Icon dialog (docs/editors/window/forms.md#icons): the icon picker, and beside it the icon
     chosen drawn large in its colour, over the colour field (the theme's primary or accent, the
     user's own, or Default, the text's). Nothing changes until Done, which keeps both. A workspace
     tab's (WorkspaceIconDialog), and a group's and an agent's through IconField; a task status's
     offers the theme's colours too (`colours`, StatusesDialog). -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import IconPicker from '#lib/components/IconPicker.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import { iconColour } from './appearance.svelte.ts';
    import ColourChoice from '#lib/components/ColourChoice.svelte';
    import ThemeColourField from './ThemeColourField.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        title:        string;
        /** The icon (an Iconify name) and its colour (`primary`, `accent`, `#rrggbb`), empty for none. */
        icon:         string;
        colour:       string;
        /** Suggested icons, the picker's first tab. */
        icons?:       string[];
        /** What's shown with no icon chosen, in the colour too (a group's default, an agent's bot). */
        placeholder?: string;
        /** The foot's button that takes the icon away: "No Icon", "Default Icon". */
        none:         string;
        /** What it does, as the button's tooltip. */
        none_tip?:    string;
        /** Colours offered in place of the theme's primary and accent alone, with what each is
            drawn as (`paint`, CSS): a status's. */
        colours?:     { value: string; label: string }[];
        paint?:       (colour: string) => string;
        onchange:     (icon: string, colour: string) => void;
        onclose:      () => void;
    }

    let { title, icon, colour, icons = [], placeholder, none, none_tip, colours, paint, onchange, onclose }: Props = $props();

    const drawn = (c: string) => (paint ? paint(c) : iconColour(c, 'var(--colour-text-primary)'));

    // What's picked here, kept only with Done. Starts from what's set when the dialog opens.
    // svelte-ignore state_referenced_locally
    let chosen = $state(icon);
    // svelte-ignore state_referenced_locally
    let tint = $state(colour);

    const shown = $derived(chosen || placeholder || '');
    const name = $derived(shown ? (shown.split(':').pop() ?? shown).replace(/-/g, ' ') : t('No icon'));

    function done() {
        onchange(chosen, tint);
        onclose();
    }

</script>

<Modal open {title} size="lg" {onclose}>
    <div class="idg">
        <IconPicker inline {icons} value={chosen} onchange={(i) => (chosen = i)} />
        <div class="idg-side">
            <div class="idg-preview" role="img" aria-label={t('Preview: {name}', { name })}>
                {#if shown}
                    <Icon icon={shown} size="4rem" colour={drawn(tint)} />
                {/if}
            </div>
            <div class="idg-name" translate={shown ? 'no' : undefined}>{name}</div>
            {#if colours}
                <ColourChoice compact={false} label={t('Colour')} options={colours} swatch={drawn} value={tint} onchange={(c) => (tint = c)} />
            {:else}
                <ThemeColourField compact={false} label={t('Colour')} none={t('Default')} value={tint} onchange={(c) => (tint = c)} />
            {/if}
        </div>
    </div>
    {#snippet footer()}
        <div class="idg-foot">
            <Button size="sm" variant="outline" icon="lucide:circle-off" disabled={!chosen} tooltip={none_tip} onclick={() => (chosen = '')}>{none}</Button>
            <div class="idg-grow"></div>
            <Button size="sm" variant="ghost" onclick={onclose}>{t('Cancel')}</Button>
            <Button size="sm" variant="solid" onclick={done}>{t('Done')}</Button>
        </div>
    {/snippet}
</Modal>

<style>

    .idg {
        display:               grid;
        grid-template-columns: minmax(0, 1fr) 11rem;
        gap:                   var(--space-md);
    }

    .idg-side {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        min-width:      0;
    }

    .idg-preview {
        display:         flex;
        align-items:     center;
        justify-content: center;
        aspect-ratio:    1;
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   var(--radius-lg);
        background:      var(--colour-bg-base);
    }

    .idg-name {
        color:      var(--colour-text-secondary);
        font-size:  var(--font-size-xs);
        text-align: center;
    }

    .idg-foot {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        width:       100%;
    }

    .idg-grow { flex: 1; }

    @media (max-width: 40rem) {
        .idg { grid-template-columns: 1fr; }
    }

</style>
