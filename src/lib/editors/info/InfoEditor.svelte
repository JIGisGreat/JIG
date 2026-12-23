<!-- Blender's Info editor: everything that happened, newest at the bottom (ActivityLog), the
     security log (the same, over its entries), or one container's output (ContainerLog), the source picked in the header
     (docs/editors/info.md#sources). Filter by kind, or by stream for a container, and search;
     the list follows new lines while scrolled to the end. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import EditorBody, { sidebarItem, toggleSidebar } from '#lib/app/EditorBody.svelte';
    import SidebarToggle from '#lib/app/SidebarToggle.svelte';
    import Button from '#lib/components/Button.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import SegmentedControl, { type SegmentOption } from '#lib/components/SegmentedControl.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import { clearLog, engine, type LogLevel } from '#lib/app/engine.svelte.ts';
    import { filtersInHeader, filtersItem } from '#lib/app/interface.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import ActivityLog from './ActivityLog.svelte';
    import ContainerLog from './ContainerLog.svelte';
    import { joinOutput, type ContainerOutput } from './container-log.svelte.ts';
    import { followSources, infoSpace, sources } from './sources.svelte.ts';
    import { loadSecurity, securityEntries, SECURITY } from './security-log.svelte.ts';
    import { stateOf } from '../containers/container-words.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // The area never changes: Area.svelte remakes its editor per area.
    // svelte-ignore state_referenced_locally
    const space = infoSpace(area);

    // ── The source ──────────────────────────────────────────────────────────

    $effect(() => followSources());

    // The security log, read as it's shown and followed live (never in JIG's log).
    const security = $derived(space.source === SECURITY);
    $effect(() => {
        if (security && engine.connected) void loadSecurity();
    });
    const security_log = $derived(security ? securityEntries() : []);

    // The container shown, joined while it is: its output is shared by every area showing it.
    const container = $derived(space.source && !security ? space.source : null);
    let output = $state.raw<ContainerOutput | null>(null);
    $effect(() => {
        const id = container;
        if (!id) return;
        const joined = untrack(() => joinOutput(id, space.source_name));
        output = joined.output;
        return () => {
            joined.leave();
            output = null;
        };
    });
    $effect(() => {
        if (output?.name) space.source_name = output.name;
    });

    const show = (id: string | null, name = '') => {
        space.source = id;
        space.source_name = name;
    };

    const source_items = (): MenuButtonItem[] => [
        { id: 'jig', label: t('JIG'), icon: 'lucide:scroll-text', checked: !space.source, onclick: () => show(null) },
        { id: SECURITY, label: t('Security'), icon: 'lucide:shield', checked: security, onclick: () => show(SECURITY) },
        ...sources.list.map((c, i) => ({
            separator: i === 0,
            id: c.id,
            label: c.name,
            icon: 'lucide:container',
            hint: stateOf(c).label,
            checked: space.source === c.id,
            onclick: () => show(c.id, c.name)
        })),
        // One no longer listed (removed) stays offered while it's shown.
        ...(container && !sources.list.some((c) => c.id === container)
            ? [{ id: container, label: space.source_name || container.slice(0, 12), icon: 'lucide:container', checked: true, separator: !sources.list.length }]
            : [])
    ];

    const source_label = $derived(
        security ? t('Security') : space.source ? space.source_name || space.source.slice(0, 12) : t('JIG')
    );
    const source_icon = $derived(security ? 'lucide:shield' : space.source ? 'lucide:container' : 'lucide:scroll-text');

    // ── Filters ─────────────────────────────────────────────────────────────

    const counts = $derived.by(() => {
        const c: Record<LogLevel, number> = { info: 0, warning: 0, error: 0, result: 0 };
        for (const e of security ? security_log : engine.log) c[e.level]++;
        return c;
    });

    // Each count in its kind's notification colour; a container's streams instead of the kinds.
    const filters = $derived<SegmentOption[]>(
        container
            ? [
                  { value: 'all', label: t('All') },
                  { value: 'stdout', label: t('stdout'), count: output?.counts.stdout ?? 0, count_colour: 'info' },
                  // Not the error colour: many programs log everything to stderr.
                  { value: 'stderr', label: t('stderr'), count: output?.counts.stderr ?? 0 }
              ]
            : [
                  { value: 'all', label: t('All') },
                  { value: 'info', label: t('Info'), count: counts.info, count_colour: 'info' },
                  { value: 'warning', label: t('Warnings'), count: counts.warning, count_colour: 'warning' },
                  { value: 'error', label: t('Errors'), count: counts.error, count_colour: 'error' },
                  { value: 'result', label: t('Results'), count: counts.result, count_colour: 'success' }
              ]
    );

    const filter = $derived<string>(container ? space.stream : space.filter);

    function setFilter(v: string) {
        if (container) space.stream = v as typeof space.stream;
        else space.filter = v as typeof space.filter;
    }

    const view_items = (): MenuButtonItem[] => [
        { id: 'source', label: t('Source'), icon: 'lucide:list-tree', children: source_items() },
        { ...filtersItem(area), separator: true },
        ...filters.map((f, i) => ({
            separator: i === 0,
            id: f.value,
            label: f.label,
            hint: f.count ? String(f.count) : undefined,
            checked: filter === f.value,
            onclick: () => setFilter(f.value)
        })),
        ...(container || security ? [] : [{ id: 'clear', label: t('Clear Log'), icon: 'lucide:trash-2', separator: true, disabled: !engine.log.length, onclick: clearLog }]),
        { ...sidebarItem(area, t('N', null, 'key')), separator: true }
    ];

    function keydown(e: KeyboardEvent) {
        const el = e.target as HTMLElement | null;
        if (layout.hovered !== area.id || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
        if (el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName))) return;
        if (e.key.toLowerCase() === 'n') {
            e.preventDefault();
            toggleSidebar(area);
        }
    }

    const menus = () => [{ id: 'view', label: t('View'), items: view_items }];

</script>

<AreaHeader {area} {menus}>
    {#snippet centre()}
        <div class="ie-tools">
            <MenuButton
                compact size="xs" items={source_items} searchable={sources.list.length > 8}
                icon={source_icon} label={source_label}
                aria_label={t('Source: {name}', { name: source_label })} tooltip={tip('What’s shown: JIG’s log, its security log, or a container’s output')}
            />
            <SearchInput compact aria_label={container ? t('Search the output') : t('Search the log')} bind:value={space.query} />
            <FilterButton inline={filtersInHeader(area)} active={filter !== 'all'} label={filters.find((f) => f.value === filter)?.label} onreset={() => setFilter('all')}>
                <SegmentedControl compact options={filters} value={filter} onchange={(v) => setFilter(v)} />
            </FilterButton>
        </div>
    {/snippet}
    {#snippet right()}
        {#if !space.source}
            <!-- Not the security log's: nothing clears it. -->
            <Button size="xs" compact variant="ghost" icon="lucide:trash-2" aria_label={t('Clear the log')} tooltip={tip('Clear the log')} disabled={!engine.log.length} onclick={clearLog} />
        {/if}
        <SidebarToggle {area} hint={t('N', null, 'key')} />
    {/snippet}
</AreaHeader>

<svelte:window onkeydown={keydown} />

<EditorBody {area}>
    {#if container && output}
        <ContainerLog {area} {output} />
    {:else if security}
        <ActivityLog {area} entries={security_log} />
    {:else}
        <ActivityLog {area} />
    {/if}
</EditorBody>

<style>

    .ie-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

</style>
