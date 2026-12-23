<!-- The skills an agent can load (docs/ai/skills/README.md): skill assets, or every skill in a
     catalogue. An agent sees each one's name and description, and loads its instructions when it
     needs them. It edits a `skills` value; a Skills socket's widget and the agent form use it. -->
<script lang="ts">

    import { line_start } from '#lib/utils/popup_style.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import PopupMenu, { type PopupMenuItem } from '#lib/components/PopupMenu.svelte';
    import { cataloguePath, library, refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
    import type { SkillEntry } from './agents.svelte.ts';

    interface Props {
        value:    SkillEntry[];
        onchange: (value: SkillEntry[]) => void;
        readonly?: boolean;
    }

    let { value, onchange, readonly = false }: Props = $props();

    void refreshLibrary();

    const plain = () => $state.snapshot(value) as SkillEntry[];

    function label(e: SkillEntry): string {
        if (e.kind === 'catalogue') {
            const path = cataloguePath(e.ref);
            return path ? t('Every skill in {catalogue}', { catalogue: path }) : t('Every skill in a catalogue that’s gone');
        }
        return library.skills.find((s) => s.key === e.ref)?.name ?? t('A skill that’s gone');
    }

    let menu = $state<{ x: number; y: number } | null>(null);

    const items = (): PopupMenuItem[] => [
        ...library.skills.map((s) => ({ id: `skill:${s.key}`, label: s.name, icon: 'lucide:book-open', description: s.description || undefined })),
        {
            id: 'catalogues',
            label: t('Whole Catalogues'),
            icon: 'lucide:library',
            separator: library.skills.length > 0,
            children: [...library.catalogues].sort((a, b) => a.path.localeCompare(b.path)).map((c) => ({ id: `catalogue:${c.id}`, label: c.path.replaceAll('/', ' › ') }))
        }
    ];

    function pick(item: PopupMenuItem) {
        const [kind, ...rest] = item.id.split(':');
        const ref = rest.join(':');
        if ((kind === 'skill' || kind === 'catalogue') && !value.some((e) => e.kind === kind && e.ref === ref)) {
            onchange([...plain(), { kind, ref } as SkillEntry]);
        }
    }

</script>

<div class="sp" inert={readonly}>
    {#each value as e, i (`${e.kind}:${e.ref}`)}
        <div class="sp-row">
            <Icon icon={e.kind === 'catalogue' ? 'lucide:library' : 'lucide:book-open'} size="0.85rem" colour="var(--colour-text-secondary)" />
            <div class="sp-label">{label(e)}</div>
            {#if e.kind === 'catalogue'}
                <Checkbox compact label={t('Inside too')} checked={e.children !== false}
                    onchange={(v) => onchange(plain().map((x, j) => (j === i ? { ...x, children: v } : x)))} />
            {/if}
            <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Remove {name}', { name: label(e) })} onclick={() => onchange(plain().filter((_, j) => j !== i))} />
        </div>
    {:else}
        <div class="sp-hint">{t('No skills.')}</div>
    {/each}
    <div>
        <Button size="xs" compact variant="ghost" icon="lucide:plus"
            onclick={(ev) => { const r = (ev.currentTarget as HTMLElement).getBoundingClientRect(); menu = { x: line_start(r), y: r.bottom + 2 }; }}>{t('Add Skill')}</Button>
    </div>
</div>

{#if menu}
    <PopupMenu compact searchable title={t('Add Skill')} x={menu.x} y={menu.y} items={items()} empty_label={t('No skills yet: make one in the Skills editor')} onpick={pick} onclose={() => (menu = null)} />
{/if}

<style>

    .sp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        font-size:      var(--font-size-xs);
    }

    .sp-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .sp-label {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .sp-hint { color: var(--colour-text-tertiary); }

</style>
