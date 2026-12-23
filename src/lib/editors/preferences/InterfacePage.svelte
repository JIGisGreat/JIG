<!-- Blender's Preferences › Interface (docs/editors/preferences/interface.md): how the window
     behaves. Saved with the layout. -->
<script lang="ts">

    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import { EDITORS, type ViewValues } from '#lib/app/editors.ts';
    import { DEFAULT_REGIONS, interfacePrefs, OPEN_EDITORS, REGION_OPTIONS, resetInterface, UI_SCALE, type OpenEditors, type Regions } from '#lib/app/interface.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import WebPicturesFields from './WebPicturesFields.svelte';
    import type { EditorType } from '#lib/app/layout.svelte.ts';
    import ViewFields from '#lib/app/ViewFields.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import PrefFields from './PrefFields.svelte';
    import PrefKind from './PrefKind.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefSub from './PrefSub.svelte';
    import PrefTab from './PrefTab.svelte';
    import QuickMenuSection from './QuickMenuSection.svelte';
    import SoundsSection from './SoundsSection.svelte';
    import HomeChoice from '#lib/editors/dashboard/HomeChoice.svelte';
    import { setSystemNotifications } from '#lib/app/notifications.svelte.ts';
    import type { ClockDate, ClockHours } from '#lib/app/tray/clock.ts';
    import { AUTOMATIC, ENGLISH, LANGUAGES, nativeName, t, textLanguage, tip, translation, type Affect } from '#lib/i18n/i18n.svelte.ts';
    import { MACHINE_TRANSLATED } from '#lib/i18n/machine-translated.ts';

    // Translation (docs/architecture/i18n/language.md#the-language): languages by their own names.
    const languages = $derived([
        { value: AUTOMATIC, label: t('Automatic'), description: tip('The browser\'s language, or English (Canada) where there\'s no translation for it') },
        ...LANGUAGES.map((tag) => ({ value: tag, label: nativeName(tag) }))
    ]);
    const affects = $derived<{ key: keyof Affect; label: string }[]>([
        { key: 'tooltips', label: t('Tooltips') },
        { key: 'interface', label: t('Interface') },
        { key: 'messages', label: t('Messages') },
        { key: 'new_data', label: t('New Data') }
    ]);
    const english = $derived(textLanguage() === ENGLISH);
    const machine = $derived(MACHINE_TRANSLATED.includes(textLanguage()));

    // The tray's clock (docs/editors/window/tray.md).
    const clock_dates = $derived([
        { value: 'off', label: t('Off') },
        { value: 'numbers', label: t('Numbers'), description: tip('As 2026-11-09, or as the language writes it') },
        { value: 'month', label: t('Month Name'), description: tip('As Nov 9') }
    ]);
    const clock_hours = $derived([
        { value: 'system', label: t('As the Language Has It') },
        { value: '12', label: t('12-Hour') },
        { value: '24', label: t('24-Hour') }
    ]);

    const described = $derived(OPEN_EDITORS.find((o) => o.value === interfacePrefs.open_editors)?.description ?? '');

    // Reset All, asked about first.
    let resetting = $state(false);

    // The editor type whose own settings are shown; a page's view state.
    let kind = $state<EditorType>('node');

    const own = (type: EditorType) => !!(interfacePrefs.editor_regions[type] || interfacePrefs.editor_view[type]);


    const label = $derived(EDITORS[kind].label);

    function set_regions(next: Partial<Regions>) {
        const all = { ...interfacePrefs.editor_regions };
        if (Object.keys(next).length) all[kind] = next;
        else delete all[kind];
        interfacePrefs.editor_regions = all;
    }

    function set_view(next: Partial<ViewValues>) {
        const all = { ...interfacePrefs.editor_view };
        if (Object.keys(next).length) all[kind] = next as ViewValues;
        else delete all[kind];
        interfacePrefs.editor_view = all;
    }

    // What the editor gives where Preferences sets nothing.
    const factory = $derived(Object.fromEntries((EDITORS[kind].view ?? []).map((o) => [o.key, o.default])));

</script>

<PrefTab id="display">
<PrefSection id="display" title={t('Display')} description={tip('How big the window is drawn, and how much it moves.')}>
    {#snippet actions()}
        <Button size="sm" variant="ghost" icon="lucide:rotate-ccw" tooltip={tip('Put every Interface setting back as JIG ships them')} onclick={() => (resetting = true)}>{t('Reset All…')}</Button>
    {/snippet}
    <PrefFields>
        <NumberField
            label={t('Resolution Scale')}
            min={UI_SCALE.min}
            max={UI_SCALE.max}
            soft_min={0.5}
            soft_max={2}
            step={0.05}
            precision={2}
            value={interfacePrefs.ui_scale}
            default_value={UI_SCALE.default}
            onchange={(v) => (interfacePrefs.ui_scale = Math.round(v * 100) / 100)}
        />
        <FieldHint>{t("Every size in the window times this, the Node Editor's nodes and the space between them included: from {min} to {max}. Backspace over it puts back {default}.", { min: UI_SCALE.min, max: UI_SCALE.max, default: UI_SCALE.default })}</FieldHint>
        <Switch label={t('Reduce Motion')} checked={interfacePrefs.reduce_motion} onchange={(v) => (interfacePrefs.reduce_motion = v)} />
        <FieldHint>{t("Background effects stay still, and nothing else moves more than it must. The system's Reduce Motion does the same, on or off here.")}</FieldHint>
    </PrefFields>
</PrefSection>

<PrefSection id="translation" title={t('Translation')} description={tip('The language JIG is shown in. Dates, times and numbers follow it too, or with Automatic the browser\'s.')}>
    <PrefFields>
        <Select
            label={t('Language')}
            options={languages}
            value={translation.language}
            helper={translation.language === AUTOMATIC ? t('Now {language}', { language: nativeName(textLanguage()) }) : undefined}
            onchange={(o) => { if (o) translation.language = o.value; }}
        />
        {#if machine}
            <FieldHint>{t('This translation was made by machine, so some of it may read oddly or be wrong. Corrections are welcome.')}</FieldHint>
        {/if}
    </PrefFields>
    <PrefSub title={t('Affect')} description={tip('What\'s translated: tooltips, the interface, the messages JIG shows, and the names given to things as they\'re made. Nothing is while the language is English (Canada).')}>
        <PrefFields>
            {#each affects as a (a.key)}
                <Switch label={a.label} disabled={english} checked={translation.translate[a.key]} onchange={(v) => (translation.translate[a.key] = v)} />
            {/each}
        </PrefFields>
    </PrefSub>
</PrefSection>

<PrefSection id="web-pictures" title={t('Pictures from the Web')} description={tip("Whether a picture from the web in Markdown or a widget's Image shows at once or waits for you to click it. Text a model wrote could put what it read in a picture's address, which showing the picture would send to that site.")}>
    <WebPicturesFields />
</PrefSection>
</PrefTab>

<PrefTab id="window">
<PrefSection id="home" title={t('Home')} description={tip("The dashboard the Home tab shows. Set as Home in a dashboard's menu or the Resource Manager chooses it too.")}>
    <PrefFields><HomeChoice compact={false} /></PrefFields>
</PrefSection>

<PrefSection id="status-bar" title={t('Status Bar')} description={tip('What the status bar shows besides the run and Notifications. Right-click the status bar for the same choices.')}>
    <PrefFields>
        <Switch label={t('Project')} checked={interfacePrefs.status_project} onchange={(v) => (interfacePrefs.status_project = v)} />
        <Switch label={t('Shortcut Hints')} checked={interfacePrefs.status_hints} onchange={(v) => (interfacePrefs.status_hints = v)} />
        <Switch label={t('JIG Version')} checked={interfacePrefs.status_version} onchange={(v) => (interfacePrefs.status_version = v)} />
        <Switch label={t('Voice Notes')} checked={interfacePrefs.status_voice_note} onchange={(v) => (interfacePrefs.status_voice_note = v)} />
    </PrefFields>
</PrefSection>

<PrefSection id="tray" title={t('Tray')} description={tip('The volume, the clock and Notifications at the right of the top bar: new mail, reminders, tasks due and chats’ replies. The clock is written as the language JIG is shown in writes the date and time.')}>
    <PrefFields>
        <Switch label={t('Show Tray')} checked={interfacePrefs.tray} onchange={(v) => (interfacePrefs.tray = v)} />
        <Select label={t('Date')} options={clock_dates} value={interfacePrefs.clock.date} onchange={(o) => { if (o) interfacePrefs.clock = { ...interfacePrefs.clock, date: o.value as ClockDate }; }} />
        <Switch label={t('Weekday')} checked={interfacePrefs.clock.weekday} onchange={(v) => (interfacePrefs.clock = { ...interfacePrefs.clock, weekday: v })} />
        <Select label={t('Hours')} options={clock_hours} value={interfacePrefs.clock.hours} onchange={(o) => { if (o) interfacePrefs.clock = { ...interfacePrefs.clock, hours: o.value as ClockHours }; }} />
        <Switch label={t('Seconds')} checked={interfacePrefs.clock.seconds} onchange={(v) => (interfacePrefs.clock = { ...interfacePrefs.clock, seconds: v })} />
        <Switch label={t('Do Not Disturb')} checked={interfacePrefs.do_not_disturb} onchange={(v) => (interfacePrefs.do_not_disturb = v)} />
        <FieldHint>{t('Do Not Disturb shows no toasts or desktop notifications but errors, warnings and agents’ questions. It’s in the tray’s pop-up too.')}</FieldHint>
    </PrefFields>
</PrefSection>

<PrefSection id="notifications" title={t('Notifications')} description={tip("Desktop notifications, the system's own, for an agent's question or reply, a run you started that finished or failed, and the tray's notifications, while JIG isn't the window in front. Turning them on asks the browser's permission.")}>
    <PrefFields>
        <Switch label={t('Desktop Notifications')} checked={interfacePrefs.system_notifications} onchange={(v) => void setSystemNotifications(v)} />
    </PrefFields>
</PrefSection>
</PrefTab>

<PrefTab id="sounds">
<PrefSection id="sounds" title={t('Sounds')} description={tip('Sounds for what happens, from uisfx.com’s library: a pack of 78 for each feel, Mechanical by default.')}>
    <SoundsSection />
</PrefSection>
</PrefTab>

<PrefTab id="editors">
<PrefSection id="open-editors" title={t('Open Editors')} description={tip("Where something is shown when the workspace has no editor for it: a chat, a workflow, an agent or a text opened from elsewhere, or a new widget. With an editor for it, it's always shown there.")}>
    <PrefFields>
        <Select
            aria_label={t('Open editors')}
            options={OPEN_EDITORS}
            value={interfacePrefs.open_editors}
            helper="{described}."
            onchange={(o) => { if (o) interfacePrefs.open_editors = o.value as OpenEditors; }}
        />
    </PrefFields>
</PrefSection>

<PrefSection id="editors" title={t("All Editors' Toolbar & Sidebar")} description={tip("How editors' toolbars (T) and sidebars (N) sit. Overlap makes them see-through, blurring what's behind them, and in the Node Editor floats them over the canvas. Swap Sides puts the toolbar on the right. While they overlap, Opacity and Blur are how they look. An area can set its own in its sidebar's Editor Settings.")}>
    <PrefFields>
        <ViewFields compact={false} options={REGION_OPTIONS} value={{ ...interfacePrefs.regions }} under={{ ...DEFAULT_REGIONS }} onchange={(next) => (interfacePrefs.regions = { ...DEFAULT_REGIONS, ...next })} />
    </PrefFields>
</PrefSection>

<PrefSection id="per-editor" title={t('Per Editor')} description={tip("One kind of editor's own settings: its toolbar and sidebar, and how it looks. What it leaves unset follows All Editors', or the editor's default. The list says which kinds have settings of their own.")}>
    <PrefKind value={kind} {own} own_text={t('Has its own settings')} reset={t('Reset to Default')} onreset={() => { set_regions({}); set_view({}); }} onchange={(k) => (kind = k)}>
        <div class="pref-kind-title">{t('{editor} Toolbar & Sidebar', { editor: label })}</div>
        <PrefFields>
            <ViewFields compact={false} options={REGION_OPTIONS} value={interfacePrefs.editor_regions[kind] ?? {}} under={{ ...interfacePrefs.regions }} inherit={t('All Editors')} onchange={set_regions} />
        </PrefFields>
        {#if EDITORS[kind].view}
            <div class="pref-kind-title">{t('{editor} View', { editor: label })}</div>
            <PrefFields>
                <ViewFields compact={false} options={EDITORS[kind].view!} value={interfacePrefs.editor_view[kind] ?? {}} under={factory} onchange={set_view} />
            </PrefFields>
        {/if}
    </PrefKind>
</PrefSection>
</PrefTab>

<PrefTab id="pies">
<PrefSection id="quick-menu" title={t('Quick Menu')} description={tip("A pie of eight commands that Alt+Q opens round the pointer: Global's in every editor, or an editor's own. Each wedge is a command from its header menus, the top bar or an area's options, or in the Node Editor a node to place.")}>
    <QuickMenuSection />
</PrefSection>
</PrefTab>

{#if resetting}
    <ConfirmDialog
        open
        variant="danger"
        title={t('Reset every Interface setting?')}
        description={tip('Every setting on this page goes back as JIG ships them: the scale, the status bar, the tray, sounds, editors and the Quick Menu. The language stays as it is.')}
        confirm_label={t('Reset All')}
        onconfirm={() => { resetting = false; resetInterface(); }}
        oncancel={() => (resetting = false)}
        onclose={() => (resetting = false)}
    />
{/if}
