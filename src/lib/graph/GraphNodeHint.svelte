<!-- The workflow's Input node says where its parameters are set: in the sidebar's Workflow tab (N),
     as Blender keeps a modifier's inputs in its panel, not on the Group Input
     (docs/editors/node-editor/nodes-and-links.md#nodes). -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        onclick: () => void;
    }

    let { onclick }: Props = $props();

</script>

<button type="button" class="gn-hint nodrag" {onclick}>{t('Set its values in the sidebar (N) › Workflow')}</button>

<style>

    .gn-hint {
        display:     block;
        margin:      var(--space-2xs) var(--space-sm) var(--space-2xs);
        padding:     0;
        border:      0;
        background:  none;
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
        text-align:  start;
        cursor:      pointer;
    }

    .gn-hint:hover { color: var(--colour-text-primary); text-decoration: underline; }

</style>
