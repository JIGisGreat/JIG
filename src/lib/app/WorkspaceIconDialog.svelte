<!-- A workspace tab's Icon dialog, from its right-click menu
     (docs/editors/window/workspaces.md#workspaces): its icon and the icon's colour (IconDialog).
     -->
<script lang="ts">

    import { GROUP_ICONS } from '#lib/graph/icons.ts';
    import IconDialog from './IconDialog.svelte';
    import { layout, setWorkspaceIcon } from './layout.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The workspace whose icon is being chosen. */
        id:        string;
        /** After the icon changes, which moves the tab. */
        onchange?: () => void;
        onclose:   () => void;
    }

    let { id, onchange, onclose }: Props = $props();

    // Icons for what a workspace is for, then groups'.
    const ICONS = [...new Set([
        'lucide:layout-panel-left', 'lucide:columns-2', 'lucide:library', 'lucide:messages-square', 'lucide:folder',
        'lucide:pen-line', 'lucide:code', 'lucide:terminal', 'lucide:list-checks', 'lucide:calendar', 'lucide:image',
        'lucide:chart-line', 'lucide:gauge', 'lucide:flask-conical', 'lucide:graduation-cap', 'lucide:briefcase',
        ...GROUP_ICONS
    ])];

    const ws = $derived(layout.workspaces.find((w) => w.id === id));

</script>

<IconDialog
    title={t('Icon for “{name}”', { name: ws?.name ?? '' })}
    icon={ws?.icon ?? ''}
    colour={ws?.icon_colour ?? ''}
    icons={ICONS}
    none={t('No Icon')}
    none_tip={tip('Show the tab’s name alone')}
    onchange={(icon, colour) => { setWorkspaceIcon(id, icon, colour); onchange?.(); }}
    {onclose}
/>
