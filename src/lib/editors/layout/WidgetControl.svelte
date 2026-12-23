<!-- A widget's control (./controls.ts), drawn with its design-system component: it keeps its value
     in the instance's scope and fires Change as its descriptor says. Keys typed in it stay in it,
     so a dashboard's shortcuts don't act on them. What's wrong with its value (./checks.ts) shows
     under it once touched, as its component's error where it takes one. -->
<script lang="ts" module>
    // Those whose component shows its error under it, unless compact (as a tooltip then); the
    // rest are shown under it here.
    const TAKES = new Set(['textfield', 'textarea', 'password', 'code', 'phone', 'counter', 'select', 'multiselect', 'date', 'time', 'colour']);
</script>

<script lang="ts">

    import { getContext } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import CalendarMonth from '#lib/components/CalendarMonth.svelte';
    import CheckboxGroup from '#lib/components/CheckboxGroup.svelte';
    import ColourPicker from '#lib/components/ColourPicker.svelte';
    import CounterInput from '#lib/components/CounterInput.svelte';
    import DatePicker from '#lib/components/DatePicker.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import MultiSelect from '#lib/components/MultiSelect.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import PasswordInput from '#lib/components/PasswordInput.svelte';
    import PhoneInput from '#lib/components/PhoneInput.svelte';
    import { nationalPart } from '#lib/components/phone-countries.ts';
    import PinInput from '#lib/components/PinInput.svelte';
    import RadioGroup from '#lib/components/RadioGroup.svelte';
    import RangeSlider from '#lib/components/RangeSlider.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Select from '#lib/components/Select.svelte';
    import Slider from '#lib/components/Slider.svelte';
    import StarRating from '#lib/components/StarRating.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TagInput from '#lib/components/TagInput.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TimePicker from '#lib/components/TimePicker.svelte';
    import { day_ts, iso_day, parse_day } from '#lib/utils/calendar.ts';
    import { isHex } from '#lib/utils/css_colour.ts';
    import type { Problem } from './checks.ts';
    import { markedDays, optionItems } from './display-items.ts';
    import { TEXT_KINDS } from './controls.ts';
    import FileControl from './FileControl.svelte';
    import { FORM_NAMES, fieldKind } from './page-forms.ts';
    import PageField from './PageField.svelte';
    import SiteSearch from './SiteSearch.svelte';
    import { listOf, type LayoutComponent, type WidgetInstance } from './layouts.svelte.ts';

    interface Props {
        inst: WidgetInstance;
        c:    LayoutComponent;
        /** How it looks, on its surface (./layout-style.ts). */
        surface?: string;
    }

    let { inst, c, surface }: Props = $props();

    const p = (id: string) => inst.prop(c, id);
    const str = (id: string) => String(p(id) ?? '');
    const num = (id: string, fallback: number) => {
        const n = Number(p(id));
        return Number.isFinite(n) ? n : fallback;
    };

    // In a Form on a published page, a plain field the page sends, by its name there.
    const formNames = getContext<(() => Record<string, string>) | undefined>(FORM_NAMES);
    const sentAs = $derived(inst.scope.startsWith('publish') ? formNames?.()[c.id] : undefined);
    const sentKind = $derived(sentAs ? fieldKind(c.type, p) : undefined);

    // The Layout section's Form: compact unless it's set to Normal.
    const compact = $derived(str('form') !== 'normal');

    const value = $derived(inst.control(c.id));
    const set = (v: unknown) => inst.setControl(c.id, v);
    const fire = () => inst.fire(c, 'change');
    const pick = (v: unknown) => { set(v); fire(); };
    const stop = (e: KeyboardEvent) => e.stopPropagation();

    // Text fires Change on leaving it or Enter, once per change; leaving it shows what's wrong.
    let focused: unknown;
    function left() {
        if (value !== focused) fire();
        else inst.touch(c.id);
    }

    function says(p: Problem): string {
        switch (p.kind) {
            case 'required': return t('Required');
            case 'email': return t('An email address, as name@example.com');
            case 'url': return t('A web address, as example.com');
            case 'integer': return t('A whole number');
            case 'min': return t('At least {n}', { n: p.n });
            case 'max': return t('At most {n}', { n: p.n });
            case 'date': return t('A date, as YYYY-MM-DD');
            case 'time': return t('A time, as HH:MM');
            case 'phone': return t('A phone number with its country’s code');
            case 'colour': return t('A colour, as #rrggbb');
            case 'length': return t(['{n} character', '{n} characters'], { n: p.n });
            case 'digits': return t('Digits only');
            case 'letters': return t('Letters and digits only');
        }
    }

    const shown = $derived(inst.shown(c.id));
    const error = $derived(shown ? says(shown) : undefined);
    const under = $derived(!!error && (!TAKES.has(c.type) || (compact && c.type !== 'colour')));

    function enter(e: KeyboardEvent) {
        if (e.key === 'Enter' && e.target instanceof HTMLInputElement) e.target.blur();
    }

    // What changes on every move or key (a drag, a number typed) fires once it settles.
    let timer: ReturnType<typeof setTimeout> | undefined;
    function settle(v: unknown) {
        set(v);
        clearTimeout(timer);
        timer = setTimeout(fire, 500);
    }

    /** A Min or Max typed as text: a number, or none when empty. */
    const bound = (id: string) => {
        const trimmed = str(id).trim();
        const n = Number(trimmed);
        return trimmed && Number.isFinite(n) ? n : undefined;
    };

    // Text, or objects read by their Value and Label (a model list's), each value once: the
    // pickers tell options apart by value, so two alike, or "[object Object]" twice, broke the page.
    const offered = $derived(optionItems(listOf(p('options'))));
    // A Data Menu's options come from the engine a moment after the widget is drawn: until
    // they do, the value chosen is offered alone, so the Select doesn't show empty meanwhile.
    const waiting = $derived(c.props.options?.kind === 'options' && !offered.options.length);
    const options = $derived(waiting && typeof value === 'string' && value ? [{ value, label: value }] : offered.options);
    const list = $derived(optionItems(listOf(value)).options.map((o) => o.value));
    /** In the Layout Editor, what of its options couldn't be shown: objects with nothing to show. */
    const leftOut = $derived(inst.scope.startsWith('layout:') ? offered.left : 0);

    const codeLength = $derived(Math.max(2, Math.min(12, num('length', 6))));

    // The country the Phone's code is from: its property's, then the one picked here.
    let country = $state<string | undefined>();
    const phoneCountry = $derived(country ?? (str('country').trim().toUpperCase() || 'CA'));

    // The month a Calendar Month shows: its day's, or this one's, until it's stepped.
    let month = $state<{ year: number; month: number } | undefined>();
    const shownMonth = $derived.by(() => {
        if (month) return month;
        const d = parse_day(value) ?? new Date();
        return { year: d.getFullYear(), month: d.getMonth() };
    });
    const dotted = $derived(c.type === 'calendar' ? new Set(markedDays(listOf(p('marked'))).flatMap((s) => { const d = parse_day(s); return d ? [day_ts(d)] : []; })) : undefined);

</script>

<div class="wc" role="presentation" onkeydown={stop}>
    {#if sentAs && sentKind}
        <PageField
            kind={sentKind}
            name={sentAs}
            label={str('label')}
            required={!!p('required')}
            {value}
            placeholder={str('placeholder')}
            options={options.map((o) => o.value)}
            min={bound('min')}
            max={bound('max')}
            step={c.type === 'slider' ? num('step', 1) : p('integer') ? 1 : undefined}
            rows={Math.max(1, Math.min(20, num('rows', 3)))}
        />
    {:else if c.type === 'textfield'}
        {@const kind = TEXT_KINDS.has(str('kind')) ? str('kind') : 'text'}
        <TextField {error}
            {surface}
            {compact}
            type={kind}
            autocomplete={kind === 'email' ? 'email' : kind === 'url' ? 'url' : undefined}
            label={str('label')}
            placeholder={str('placeholder')}
            value={String(value ?? '')}
            oninput={(e) => set((e.currentTarget as HTMLInputElement).value)}
            onfocus={() => (focused = value)}
            onblur={left}
            onkeydown={enter}
        />
    {:else if c.type === 'textarea'}
        {@const rows = Math.max(1, Math.min(20, num('rows', 3)))}
        <TextArea {error}
            {surface}
            {compact}
            label={str('label')}
            {rows}
            height="calc({rows} * 1.35em + 0.75rem)"
            value={String(value ?? '')}
            oninput={(e) => set((e.currentTarget as HTMLTextAreaElement).value)}
            onfocus={() => (focused = value)}
            onblur={left}
        />
    {:else if c.type === 'password'}
        <div role="presentation" onkeydown={enter}>
            <PasswordInput {error}
                {surface}
                {compact}
                label={str('label')}
                placeholder={str('placeholder')}
                autocomplete="off"
                value={String(value ?? '')}
                oninput={(e) => set((e.currentTarget as HTMLInputElement).value)}
                onfocus={() => (focused = value)}
                onblur={left}
            />
        </div>
    {:else if c.type === 'code'}
        <PinInput {error}
            {surface}
            {compact}
            label={str('label') || undefined}
            length={codeLength}
            value={String(value ?? '')}
            type={str('kind') === 'alphanumeric' ? 'alphanumeric' : 'numeric'}
            masked={!!p('masked')}
            onchange={set}
            oncomplete={pick}
        />
    {:else if c.type === 'phone'}
        <PhoneInput {error}
            {surface}
            {compact}
            label={str('label') || undefined}
            country={phoneCountry}
            value={nationalPart(String(value ?? ''), phoneCountry)}
            onchange={(full, _n, picked) => { country = picked.code; settle(full); }}
        />
    {:else if c.type === 'search' && inst.scope.startsWith('publish')}
        <SiteSearch {compact} placeholder={str('placeholder')} />
    {:else if c.type === 'search'}
        <SearchInput {compact} fill placeholder={str('placeholder') || undefined} aria_label={str('placeholder') || t('Search')} settle={400} value={String(value ?? '')} onsearch={pick} />
    {:else if c.type === 'number'}
        <NumberField {surface} {compact} label={str('label')} integer={!!p('integer')} min={bound('min')} max={bound('max')} value={Number(value) || 0} onchange={settle} />
    {:else if c.type === 'counter'}
        <CounterInput {error} {surface} {compact} label={str('label') || undefined} min={bound('min')} max={bound('max')} value={typeof value === 'number' ? value : undefined} onchange={(v) => settle(v ?? null)} />
    {:else if c.type === 'slider'}
        <Slider
            {compact}
            label={str('label') || undefined}
            min={num('min', 0)}
            max={num('max', 100)}
            step={num('step', 1) || 1}
            unit={str('unit')}
            show_value={!!p('show')}
            value={Number(value) || 0}
            onchange={settle}
        />
    {:else if c.type === 'range'}
        {@const [low, high] = listOf(value).map(Number)}
        <RangeSlider
            {compact}
            label={str('label') || undefined}
            min={num('min', 0)}
            max={num('max', 100)}
            step={num('step', 1) || 1}
            unit={str('unit')}
            show_value={!!p('show')}
            low={Number.isFinite(low) ? low : num('min', 0)}
            high={Number.isFinite(high) ? high : num('max', 100)}
            onchange={(l, h) => settle([l, h])}
        />
    {:else if c.type === 'rating'}
        <StarRating {compact} label={str('label') || undefined} max={Math.max(1, Math.min(10, num('max', 5)))} size={compact ? undefined : '1.25rem'} value={Number(value) || 0} onchange={pick} />
    {:else if c.type === 'switch'}
        <Switch {compact} label={str('label')} checked={!!value} onchange={pick} />
    {:else if c.type === 'colour'}
        <ColourPicker {error} compact label={str('label') || undefined} value={isHex(String(value ?? '')) ? String(value) : '#000000'} onchange={settle} />
    {:else if c.type === 'checkboxes'}
        <CheckboxGroup {compact} label={str('label') || undefined} items={options} value={list} direction={str('direction') === 'horizontal' ? 'horizontal' : 'vertical'} onchange={pick} />
    {:else if c.type === 'choice'}
        {#if str('style') === 'segments'}
            <SegmentedControl {surface} {compact} label={str('label') || undefined} {options} value={String(value ?? '')} direction={str('segments_direction') === 'vertical' ? 'vertical' : 'horizontal'} onchange={pick} />
        {:else}
            <RadioGroup {compact} label={str('label') || undefined} items={options} value={String(value ?? '')} direction={str('direction') === 'horizontal' ? 'horizontal' : 'vertical'} onchange={pick} />
        {/if}
    {:else if c.type === 'select'}
        <Select {error} {surface} {compact} label={str('label')} {options} value={String(value ?? '')} placeholder={t('Choose…')} onchange={(o) => { if (o) pick(o.value); }} />
    {:else if c.type === 'multiselect'}
        <MultiSelect {error} {surface} {compact} label={str('label') || undefined} {options} value={list} placeholder={str('placeholder') || t('Choose…')} max={num('max', 0) || undefined} onchange={pick} />
    {:else if c.type === 'tags'}
        <TagInput {surface} {compact} label={str('label')} placeholder={str('placeholder')} value={list} onchange={pick} />
    {:else if c.type === 'date'}
        <DatePicker {error} {surface} {compact} label={str('label')} placeholder={t('None')} value={parse_day(value)} onselect={(d) => pick(d ? iso_day(d) : '')} />
    {:else if c.type === 'time'}
        <TimePicker {error} {surface} {compact} label={str('label')} placeholder={t('None')} step={Math.max(1, Math.min(60, num('step', 5)))} value={String(value ?? '')} onchange={pick} />
    {:else if c.type === 'calendar'}
        <div class="wc-month">
            <CalendarMonth
                {compact}
                bind:year={() => shownMonth.year, (year) => (month = { ...shownMonth, year })}
                bind:month={() => shownMonth.month, (m) => (month = { ...shownMonth, month: m })}
                value={parse_day(value)}
                {dotted}
                onpick={(d) => pick(iso_day(d))}
            />
        </div>
    {:else if c.type === 'imagefield' || c.type === 'filefield'}
        <FileControl label={str('label')} value={String(value ?? '')} picture={c.type === 'imagefield'} folder={str('folder')} drop={!!p('drop')} onchange={pick} />
    {/if}
    {#if leftOut}
        <div class="wc-error"><FieldHint variant="warning">{t(['{n} option is left out: options need text, or objects with a Value, Label or Name.', '{n} options are left out: options need text, or objects with a Value, Label or Name.'], { n: leftOut })}</FieldHint></div>
    {/if}
    {#if under}<div class="wc-error"><FieldHint variant="error">{error}</FieldHint></div>{/if}
</div>

<style>

    /* What it draws fills its box (./WidgetNode.svelte). */
    .wc {
        display:        flex;
        flex-direction: column;
        min-width:      0;
    }

    .wc > :global(*) { flex: 1 1 auto; }

    .wc > .wc-error { flex: none; }

    /* A month's days grow with its width, so it stops at a calendar's. */
    .wc-month { max-inline-size: 22rem; }

</style>
