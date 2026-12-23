<!-- An icon and its colour as a form field (docs/editors/window/forms.md#icons): the icon picker's
     button, the icon in its colour, opening the Icon dialog. A group's icon and an agent's. -->
<script lang="ts">

    import IconPicker from '#lib/components/IconPicker.svelte';
    import { iconColour } from './appearance.svelte.ts';
    import IconDialog from './IconDialog.svelte';

    interface Props {
        label:        string;
        /** The dialog's title. */
        title:        string;
        icon:         string;
        colour:       string;
        icons?:       string[];
        placeholder?: string;
        none:         string;
        none_tip?:    string;
        compact?:     boolean;
        disabled?:    boolean;
        onchange:     (icon: string, colour: string) => void;
    }

    let { label, title, icon, colour, icons, placeholder, none, none_tip, compact = false, disabled = false, onchange }: Props = $props();

    let open = $state(false);

</script>

<IconPicker {compact} {label} {placeholder} {disabled} value={icon} colour={iconColour(colour)} onopen={() => (open = true)} />
{#if open}
    <IconDialog {title} {icon} {colour} {icons} {placeholder} {none} {none_tip} {onchange} onclose={() => (open = false)} />
{/if}
