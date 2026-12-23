<!-- A Quick Menu wedge's picker in Preferences › Interface › Pies
     (docs/editors/preferences/interface.md#pies): the command palette's search over what the scope
     offers (`quickOptions`), its commands under the menus they're in, and for the Node Editor its
     node types under the Add menu's, found by the words Shift+A finds them by (`nodeChoices`);
     Empty clears the wedge. Built only while it's open. -->
<script lang="ts">

    import CommandPalette, { type CommandItem } from '#lib/components/CommandPalette.svelte';
    import type { EditorType } from '#lib/app/layout.svelte.ts';
    import { quickOptions } from '#lib/app/palette.svelte.ts';
    import { nodeWedge, type QuickItem } from '#lib/app/pies.ts';
    import { nodeChoices } from '#lib/graph/quick-add.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        open:     boolean;
        scope:    'global' | EditorType;
        /** The wedge's place, naming the dialog ("Top (8)"). */
        place:    string;
        /** A line under the list: what isn't offered, and why. */
        note?:    string;
        onpick:   (item: QuickItem | null) => void;
    }

    let {
        open  = $bindable(),
        scope,
        place,
        note  = '',
        onpick,
    }: Props = $props();

    /** The menu a command is in, as its heading: the top bar's or an editor's, and the first
        of its menus ("Top Bar › Edit", "Node Editor › View"); Area's options alone. */
    function menuOf(it: CommandItem): string {
        const parts = it.subtitle?.split(' › ') ?? [];
        if (!it.group || parts[0] === it.group) return parts.slice(0, 2).join(' › ') || (it.group ?? '');
        return parts.length ? `${it.group} › ${parts[0]}` : it.group;
    }

    const kept = (it: { id: string; label: string; icon?: string; shortcut?: string; subtitle?: string }): QuickItem =>
        ({ id: it.id, label: it.label, ...(it.icon && { icon: it.icon }), ...(it.shortcut && { hint: it.shortcut }), ...(it.subtitle && { path: it.subtitle }) });

    /** How many node types are listed while the search is empty: each category is a group of its
        own, so the palette's per-group limit caps none of them, and drawing hundreds of rows with
        icons took a second. Typing lists every match. */
    const NODES_AT_REST = 30;

    /** What's typed, so the list stays short until there's something to search. */
    let typed = $state(false);

    const items = $derived.by((): CommandItem[] => {
        if (!open) return [];
        const empty: CommandItem = { id: '', label: t('Empty'), icon: 'lucide:circle-dashed', subtitle: t('No command in this wedge'), action: () => onpick(null) };
        const choices = scope === 'node' ? nodeChoices() : [];
        // The header's Add menu lists the node types too: their wedges are the Nodes', placed
        // where the pie opens. What else it adds (assets, groups) stays a command.
        const types = new Set(choices.map((n) => n.type));
        const commands = quickOptions(scope).items
            .filter((it) => !(it.id.startsWith('node:add/') && types.has(it.id.slice(it.id.lastIndexOf('/') + 1))))
            .map((it): CommandItem => ({ ...it, group: menuOf(it), disabled: false, action: () => onpick(kept(it)) }));
        const nodes = choices.map((n): CommandItem => {
            const subtitle = [t('Nodes'), n.path].filter(Boolean).join(' › ');
            return {
                id: nodeWedge(n.type),
                label: n.label,
                icon: n.icon,
                subtitle,
                keywords: n.keywords,
                group: subtitle,
                action: () => onpick(kept({ id: nodeWedge(n.type), label: n.label, icon: n.icon, subtitle }))
            };
        });
        return [empty, ...commands, ...(typed ? nodes : nodes.slice(0, NODES_AT_REST))];
    });

    const hidden_nodes = $derived(scope === 'node' && !typed && open ? t('Type to search the node types.') : '');

</script>

<CommandPalette
    bind:open
    {items}
    note={[note, hidden_nodes].filter(Boolean).join(' ')}
    onquery={(q) => (typed = q.trim() !== '')}
    label={t('Choose the {place} wedge', { place })}
    placeholder={scope === 'node' ? t('Search commands and nodes…') : t('Search commands…')}
/>
