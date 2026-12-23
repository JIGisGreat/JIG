<!-- The Database editor's sidebar (N, docs/editors/database.md#layout): the selected record. Its id,
     then each field with an editor suited to its value: text, a number, a switch, a date, a link to
     another record (which can be followed), or JSON for objects and lists; vectors show their
     length and first numbers. Add Field, remove a field from its row's menu, the record's edges
     (`RecordEdges`), and Raw JSON for the whole record. An edge's record shows its two ends first. Every change is saved at once, as an undo step. System records can only be read. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import CodeEditor from '#lib/components/CodeEditor.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import { isEdge, isVector, replaceRecord, tagged, updateRecord, type DatabaseName, type DbRecord, type Kind } from './database.svelte.ts';
    import RecordEdges from './RecordEdges.svelte';

    interface Props {
        record:   DbRecord | undefined;
        database: DatabaseName;
        readonly: boolean;
        /** Follow a link: show the record it points to. */
        onfollow: (id: string) => void;
    }

    let { record: r, database: db, readonly, onfollow }: Props = $props();

    // An edge's ends are shown above its fields, not as fields: they can't be changed.
    const edge = $derived(!!r && isEdge(r));
    const fields = $derived(r ? Object.keys(r).filter((k) => k !== 'id' && k !== '$kinds' && !(edge && (k === 'in' || k === 'out'))) : []);

    const KIND_LABELS: Record<Kind, string> = $derived({
        link: t('Link'), datetime: t('Date'), uuid: t('UUID'), duration: t('Duration'), decimal: t('Decimal'),
        bytes: t('Bytes (base64)'), geometry: t('Geometry'), table: t('Table')
    });

    // A value that's null, written as SurrealQL and JSON write it, in any language.
    const NULL = 'null';

    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter' && (e.currentTarget as HTMLElement).tagName === 'INPUT') (e.currentTarget as HTMLInputElement).blur();
    };
    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;

    function set(field: string, value: unknown, name = t('Change Field')) {
        if (r) void updateRecord(r, { [field]: value }, name);
    }

    /** A typed field written back with its type, so a link stays a link. */
    function setKind(field: string, kind: Kind, value: string) {
        if (!value.trim()) return set(field, null, t('Clear Field'));
        set(field, kind === 'geometry' || kind === 'table' ? value : { [`$${kind}`]: value.trim() });
    }

    function setJson(field: string, value: string) {
        try {
            set(field, JSON.parse(value));
        } catch {
            report('error', rpt("“{field}” isn't valid JSON, so it wasn't saved", { field }));
        }
    }

    // ── Adding fields ────────────────────────────────────────────────────────

    let new_field = $state('');

    function addField() {
        const name = new_field.trim();
        if (!r || !name) return;
        if (name in r || name === 'id') return report('warning', rpt('The record already has “{field}”', { field: name }));
        if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) return report('warning', rpt('A field name is letters, digits and underscores, starting with a letter'));
        new_field = '';
        set(name, '', t('Add Field'));
    }

    // ── Raw JSON ─────────────────────────────────────────────────────────────

    let raw_open = $state(false);
    let raw = $state('');
    // Shown fresh for each record and after each change, unless it's being edited.
    let raw_edited = $state(false);
    $effect(() => {
        const rec = r;
        if (!raw_edited) raw = rec ? JSON.stringify(tagged(rec), null, 2) : '';
    });

    async function applyRaw() {
        if (!r) return;
        let data: unknown;
        try {
            data = JSON.parse(raw);
        } catch {
            return report('error', rpt("The record isn't valid JSON, so it wasn't saved"));
        }
        if (!data || typeof data !== 'object' || Array.isArray(data)) return report('error', rpt('A record is an object of fields'));
        if (await replaceRecord(r, data as Record<string, unknown>)) raw_edited = false;
    }

</script>

<div class="rs nowheel">
    {#if !r}
        <div class="rs-muted">{t('Select a record to see its fields.')}</div>
    {:else}
        <div class="rs-id">
            <div class="rs-id-text" data-tooltip={r.id}>{r.id}</div>
            <Button size="xs" compact variant="ghost" icon="lucide:copy" aria_label={t('Copy the id')} tooltip={tip('Copy the id')} onclick={() => void navigator.clipboard.writeText(r!.id)} />
        </div>
        {#if readonly}
            <div class="rs-muted">{t("JIG's own record: it can be read here, not changed.")}</div>
        {/if}
        {#if edge}
            {#each [[t('From'), String(r.in)], [t('To'), String(r.out)]] as [label, end] (label)}
                <div class="rs-row">
                    <div class="rs-end">{label}</div>
                    <div class="rs-grow rs-end-id" translate="no" data-tooltip={end}>{end}</div>
                    <Button size="xs" compact variant="ghost" icon="lucide:arrow-right" aria_label={t('Show {id}', { id: end })} tooltip={tip('Show {id}', { id: end })} onclick={() => onfollow(end)} />
                </div>
            {/each}
        {/if}

        {#each fields as field (field)}
            {@const v = r[field]}
            {@const kind = r.$kinds?.[field]}
            <div class="rs-field">
                <div class="rs-label">
                    <div class="rs-name" data-tooltip={field}>{field}</div>
                    {#if kind}<div class="rs-kind">{KIND_LABELS[kind]}</div>{/if}
                    {#if !readonly}
                        <MenuButton size="xs" compact icon="lucide:ellipsis" aria_label={t('{field} menu', { field })} items={() => [
                            { id: 'remove', label: t('Remove Field'), icon: 'lucide:x', onclick: () => set(field, null, t('Remove Field')) },
                            { id: 'copy', label: t('Copy Value'), icon: 'lucide:copy', onclick: () => void navigator.clipboard.writeText(typeof v === 'string' ? v : JSON.stringify(v)) }
                        ]} />
                    {/if}
                </div>
                {#if kind === 'link'}
                    <div class="rs-row">
                        <div class="rs-grow">
                            <TextField compact aria_label={field} value={String(v)} disabled={readonly} onchange={(e) => setKind(field, 'link', text(e))} onkeydown={stop} />
                        </div>
                        <Button size="xs" compact variant="ghost" icon="lucide:arrow-right" aria_label={t('Show the linked record')} tooltip={tip('Show the linked record')} onclick={() => onfollow(String(v))} />
                    </div>
                {:else if kind}
                    <TextField compact aria_label={field} value={typeof v === 'string' ? v : JSON.stringify(v)} disabled={readonly || kind === 'geometry' || kind === 'table'} onchange={(e) => setKind(field, kind, text(e))} onkeydown={stop} />
                {:else if typeof v === 'boolean'}
                    <Switch compact checked={v} disabled={readonly} onchange={(checked) => set(field, checked)} />
                {:else if typeof v === 'number'}
                    <NumberField compact value={v} integer={Number.isInteger(v)} disabled={readonly} onchange={(n) => set(field, n)} />
                {:else if typeof v === 'string'}
                    {#if v.includes('\n') || v.length > 60}
                        <TextArea compact aria_label={field} value={v} rows={4} resize="vertical" disabled={readonly} onchange={(e) => set(field, text(e))} onkeydown={(e) => e.stopPropagation()} />
                    {:else}
                        <TextField compact aria_label={field} value={v} disabled={readonly} onchange={(e) => set(field, text(e))} onkeydown={stop} />
                    {/if}
                {:else if isVector(v)}
                    <div class="rs-vector" data-tooltip={tip('Edit vectors in Raw JSON')}>
                        {t(['{n} number: {first}, …', '{n} numbers: {first}, …'], { n: v.length, first: v.slice(0, 4).map((x) => +x.toFixed(4)).join(', ') })}
                    </div>
                {:else if v === null || v === undefined}
                    <TextField compact aria_label={field} placeholder={NULL} disabled={readonly} onchange={(e) => set(field, text(e))} onkeydown={stop} />
                {:else}
                    <div class="rs-json">
                        <TextArea compact aria_label={field} value={JSON.stringify(v, null, 2)} rows={Math.min(8, JSON.stringify(v, null, 2).split('\n').length)} resize="vertical" disabled={readonly} onchange={(e) => setJson(field, text(e))} onkeydown={(e) => e.stopPropagation()} />
                    </div>
                {/if}
            </div>
        {/each}

        {#if !readonly}
            <div class="rs-add">
                <div class="rs-grow">
                    <TextField compact aria_label={t('New field name')} placeholder={t('New field name')} value={new_field}
                        oninput={(e) => (new_field = text(e))}
                        onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') addField(); }} />
                </div>
                <Button size="xs" compact variant="ghost" icon="lucide:plus" disabled={!new_field.trim()} onclick={addField}>{t('Add Field')}</Button>
            </div>
        {/if}

        {#if !edge}
            <RecordEdges id={r.id} {db} {readonly} {onfollow} />
        {/if}

        <CollapsibleSection compact title={t('Raw JSON')} open={raw_open} ontoggle={(o) => (raw_open = o)}>
            <div class="rs-raw">
                <CodeEditor compact language="json" line_numbers={false} wrap readonly={readonly} bind:value={raw}
                    onchange={() => (raw_edited = true)} aria_label={t('The record as JSON')} />
            </div>
            {#if !readonly}
                <div class="rs-row rs-raw-actions">
                    <div class="rs-muted rs-grow">{t('Links and dates are written {link} and {datetime}.', { link: '{"$link": …}', datetime: '{"$datetime": …}' })}</div>
                    <Button size="xs" compact variant="ghost" disabled={!raw_edited} onclick={() => (raw_edited = false)}>{t('Revert')}</Button>
                    <Button size="xs" compact variant="solid" disabled={!raw_edited} onclick={() => void applyRaw()}>{t('Apply')}</Button>
                </div>
            {/if}
        </CollapsibleSection>
    {/if}
</div>

<style>

    .rs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .rs-muted { color: var(--colour-text-tertiary); }

    .rs-id {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        padding-bottom: var(--space-2xs);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
    }

    .rs-id-text {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-family:   var(--font-family-mono);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-primary);
    }

    .rs-field {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .rs-label {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-height:  1.25rem;
        color:       var(--colour-text-secondary);
    }

    .rs-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-weight:   var(--font-weight-semibold);
    }

    .rs-kind {
        padding:       0 var(--space-2xs);
        border-radius: var(--radius-sm);
        background:    var(--colour-state-hover);
        color:         var(--colour-text-tertiary);
        font-size:     var(--font-size-xs);
    }

    .rs-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .rs-grow { flex: 1; min-width: 0; }

    .rs-end {
        min-width:   3rem;
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .rs-end-id {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-family:   var(--font-family-mono);
    }

    .rs-vector {
        padding:     var(--space-2xs) 0;
        color:       var(--colour-text-secondary);
        font-family: var(--font-family-mono);
    }

    .rs-json :global(textarea) { font-family: var(--font-family-mono); }

    .rs-add {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        margin-top:  var(--space-2xs);
    }

    .rs-raw {
        position: relative;
        height:   16rem;
        display:  flex;
        border:   var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        overflow: hidden;
    }

    .rs-raw-actions { margin-top: var(--space-2xs); }

</style>
