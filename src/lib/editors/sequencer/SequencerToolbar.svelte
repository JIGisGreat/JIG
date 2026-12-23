<!-- The Video Sequencer's toolbar (T, docs/editors/sequencer.md#the-toolbar): Blender's tools,
     Select and Blade, then buttons for what's done to strips most, Split, Delete, Mute or Unmute,
     Link or Unlink, and Cross-dissolve, the Strip and Add menus' own items, so each is the same
     action and greyed when it is. Mute and Link each turn to their undoing when the selection is
     all muted, or all linked together. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { addMenu, stripMenu, type Editing } from './sequencer-menus.ts';
    import type { SequencerTool } from './sequencer-space.svelte.ts';

    interface Props {
        editing: Editing;
    }

    let { editing }: Props = $props();

    const space = $derived(editing.sq.space);

    const tools = (): { tool: SequencerTool; icon: string; label: string; tooltip: string }[] => [
        { tool: 'select', icon: 'lucide:mouse-pointer-2', label: t('Select'), tooltip: tip('Select: click a strip to select it, drag it to move it, drag on nothing to select a box') },
        { tool: 'blade', icon: 'lucide:scissors-line-dashed', label: t('Blade'), tooltip: tip('Blade: click a strip to cut it, and those linked, where you click') }
    ];

    const actions = $derived.by((): MenuButtonItem[] => {
        const sq = editing.sq;
        const ids = new Set(sq.chosen());
        const chosen = (sq.info?.strips ?? []).filter((s) => ids.has(s.id));
        const muted = chosen.length > 0 && chosen.every((s) => s.mute);
        const link = chosen[0]?.link;
        const together = !!link && chosen.every((s) => s.link === link);
        const shown = ['split', 'delete', muted ? 'unmute' : 'mute', together ? 'unlink' : 'link'];
        const strip = stripMenu(editing).filter((i) => shown.includes(i.id));
        return [...strip, ...addMenu(editing).filter((i) => i.id === 'dissolve')];
    });

    const said = (i: MenuButtonItem) => {
        const what = i.description ? t('{label}: {value}', { label: i.label, value: i.description }) : i.label;
        const key = i.keys ?? i.hint;
        return key ? tip('{what} ({key})', { what, key }) : what;
    };

</script>

<div class="sqt">
    <div class="sqt-group" role="toolbar" aria-label={t('Tools')}>
        {#each tools() as tl (tl.tool)}
            <Button
                compact
                width="full"
                size="sm"
                variant={space.tool === tl.tool ? 'solid' : 'ghost'}
                icon={tl.icon}
                tooltip={tl.tooltip}
                onclick={() => (space.tool = tl.tool)}
            >{tl.label}</Button>
        {/each}
    </div>
    <div class="sqt-group" role="toolbar" aria-label={t('Strip')}>
        {#each actions as a (a.id)}
            <Button
                compact
                width="full"
                size="sm"
                variant="ghost"
                icon={a.icon}
                disabled={a.disabled}
                tooltip={said(a)}
                onclick={() => a.onclick?.()}
            >{a.label}</Button>
        {/each}
    </div>
</div>


<style>

    .sqt {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        padding:        var(--space-xs);
        overflow-y:     auto;
    }

    .sqt-group {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .sqt-group + .sqt-group {
        padding-top: var(--space-sm);
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .sqt :global(.btn) { justify-content: flex-start; }

</style>
