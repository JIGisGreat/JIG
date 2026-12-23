<!-- Blender's Themes, simplified (docs/editors/preferences/themes.md): the window's theme
     (docs/library/themes.md) and its light or dark side or the system's, and the background behind the editors
     (a picture and an effect), for all of them and for each kind, laid out as Interface's Editors
     are, and the sign-in screen's, the node editor's Noodle Curving and zone colours, and a maximized area's outline. Saved
     with the layout. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import ColourPicker from '#lib/components/ColourPicker.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import {
        appearance, layered, MAXIMIZED_DEFAULT, NO_BACKGROUND, NOODLE_CURVING, type Background, type ThemeMode
    } from '#lib/app/appearance.svelte.ts';
    import BackgroundFields from '#lib/app/BackgroundFields.svelte';
    import ThemeColourField from '#lib/app/ThemeColourField.svelte';
    import { EDITORS } from '#lib/app/editors.ts';
    import type { EditorType } from '#lib/app/layout.svelte.ts';
    import PrefFields from './PrefFields.svelte';
    import PrefKind from './PrefKind.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefTab from './PrefTab.svelte';
    import { registry } from '#lib/graph/registry.svelte.ts';
    import { zoneColour } from '#lib/graph/zones.ts';
    import { cssHex } from '#lib/utils/css_colour.ts';
    import { findTheme, themes } from '#lib/editors/theme/themes.svelte.ts';
    import { DEFAULT_THEME, showTheme } from '#lib/editors/theme/theme-view.svelte.ts';

    const THEMES = $derived([
        { value: 'system', label: t('System'), description: tip('Light or dark as the operating system is') },
        { value: 'light', label: t('Light'), description: tip('Always light') },
        { value: 'dark', label: t('Dark'), description: tip('Always dark') }
    ]);

    // Every theme, the built-in ones first (docs/library/themes.md#themes-as-assets).
    const theme_options = $derived(themes.list.map((x) => ({ value: x.id, label: x.name, description: x.description })));
    // One deleted shows JIG Default, as the window does.
    const theme_shown = $derived(findTheme(appearance.theme_id)?.id ?? DEFAULT_THEME);

    // The editor type whose own background is shown; a page's view state, kept for the session.
    let kind = $state<EditorType>('node');
    const own = (type: EditorType) => !!appearance.editors[type];

    function set_kind(next: Background) {
        const all = { ...appearance.editors };
        if (Object.keys(next).length) all[kind] = next;
        else delete all[kind];
        appearance.editors = all;
    }

    const plain = (b: Background) => JSON.stringify(b) === JSON.stringify(NO_BACKGROUND);
    const changed = $derived(
        appearance.theme !== 'system' || !!appearance.theme_id || !!appearance.primary || !!appearance.accent ||
        !plain(appearance.background) || Object.keys(appearance.editors).length > 0 ||
        Object.keys(appearance.sign_in).length > 0 || appearance.sign_in_same ||
        appearance.noodle_curving !== NOODLE_CURVING.default || Object.keys(appearance.zones).length > 0 ||
        JSON.stringify(appearance.maximized) !== JSON.stringify(MAXIMIZED_DEFAULT)
    );

    // Each kind of zone, by its Input's type
    // (docs/graph/zones/inspecting-and-editing.md#in-the-node-editor).
    const zones = $derived(registry.nodes.filter((n) => n.zone));

    // Reset All, asked about first.
    let resetting = $state(false);

    function reset() {
        resetting = false;
        appearance.theme = 'system';
        appearance.theme_id = null;
        appearance.primary = null;
        appearance.accent = null;
        appearance.background = { ...NO_BACKGROUND };
        appearance.editors = {};
        appearance.sign_in = {};
        appearance.sign_in_same = false;
        appearance.noodle_curving = NOODLE_CURVING.default;
        appearance.zones = {};
        appearance.maximized = { ...MAXIMIZED_DEFAULT };
    }

</script>

<PrefTab id="theme">
<PrefSection id="theme" title={t('Theme')} description={tip("The window's whole look, and whether it's shown light or dark.")}>
    {#snippet actions()}
        <Button size="sm" variant="ghost" icon="lucide:rotate-ccw" disabled={!changed} tooltip={tip('Put the theme, colours, backgrounds, links and outline back as JIG ships them')} onclick={() => (resetting = true)}>{t('Reset All…')}</Button>
    {/snippet}
    <PrefFields>
        <Select
            label={t('Theme')}
            options={theme_options}
            value={theme_shown}
            helper={theme_options.find((x) => x.value === theme_shown)?.description || undefined}
            onchange={(o) => { if (o) appearance.theme_id = o.value === DEFAULT_THEME ? null : o.value; }}
        />
        <div>
            <Button size="sm" variant="outline" icon="lucide:palette" tooltip={tip('Open it in the Theme Editor, to see it whole or change it')}
                onclick={() => void showTheme(findTheme(theme_shown)?.key ?? theme_shown)}>{t('Edit in Theme Editor')}</Button>
        </div>
        <Select
            label={t('Light or Dark')}
            options={THEMES}
            value={appearance.theme}
            helper={`${THEMES.find((x) => x.value === appearance.theme)?.description}.`}
            onchange={(o) => { if (o) appearance.theme = o.value as ThemeMode; }}
        />
    </PrefFields>
</PrefSection>

<PrefSection id="maximized-area" title={t('Maximized Area')} description={tip('How an area shown alone (Ctrl+Space) is told apart from a workspace of one area. The top bar shows Back to Previous in place of the workspace tabs either way.')}>
    <PrefFields>
        <Switch label={t('Outline')} checked={appearance.maximized.outline} onchange={(v) => (appearance.maximized.outline = v)} />
        <FieldHint>{t('A line round the maximized area, in the colour below.')}</FieldHint>
        {#if appearance.maximized.outline}
            <ThemeColourField compact={false} value={appearance.maximized.colour} onchange={(c) => (appearance.maximized.colour = c)} />
            <NumberField slider integer label={t('Opacity (%)')} min={0} max={100} value={appearance.maximized.opacity} onchange={(v) => (appearance.maximized.opacity = Math.round(v))} />
        {/if}
    </PrefFields>
</PrefSection>
</PrefTab>

<PrefTab id="background">
<PrefSection id="background" title={t('All Editors')} description={tip("What's behind every editor, unless its kind or its area sets one: a picture, dimmed and blurred so what's over it reads, and an effect drawn over it. Editors show it wherever they have no background of their own. An area can set its own in its sidebar's Editor Settings.")}>
    <PrefFields>
        <BackgroundFields
            compact={false}
            value={appearance.background}
            under={NO_BACKGROUND}
            what={t('every editor')}
            onchange={(next) => (appearance.background = layered(NO_BACKGROUND, next))}
        />
    </PrefFields>
</PrefSection>

<PrefSection id="per-editor-background" title={t('Per Editor')} description={tip("One kind of editor's own background. What it leaves unset follows All Editors'. The list says which kinds have one of their own.")}>
    <PrefKind value={kind} {own} own_text={t('Has its own background')} reset={t('Same as All Editors')} onreset={() => set_kind({})} onchange={(k) => (kind = k)}>
        <div class="pref-kind-title">{t('{editor} Background', { editor: EDITORS[kind].label })}</div>
        <PrefFields>
            <BackgroundFields
                compact={false}
                same={false}
                value={appearance.editors[kind] ?? {}}
                under={appearance.background}
                inherit={t('All Editors')}
                what={t('every {editor}', { editor: EDITORS[kind].label })}
                onchange={set_kind}
            />
        </PrefFields>
    </PrefKind>
</PrefSection>

<PrefSection id="sign-in-background" title={t('Sign-in Screen')} description={tip("What's behind the sign-in page, a recovery code's step too, and setup again after a reset that removed the authenticator. Empty, the page is plain.")}>
    <PrefFields>
        <FieldHint>{t("Seen by anyone who reaches JIG's page: it shows before signing in.")}</FieldHint>
        <Switch label={t('Same as All Editors')} checked={appearance.sign_in_same} onchange={(v) => (appearance.sign_in_same = v)} />
        {#if !appearance.sign_in_same}
            <BackgroundFields
                compact={false}
                value={appearance.sign_in}
                under={NO_BACKGROUND}
                what={t('the sign-in screen')}
                onchange={(next) => (appearance.sign_in = next)}
            />
        {/if}
    </PrefFields>
</PrefSection>
</PrefTab>

<PrefTab id="node-editor">
<PrefSection id="node-editor" title={t('Node Editor')} description={tip("How the links between nodes are drawn, and the colour of each kind of zone's region, in every node editor.")}>
    <PrefFields>
        <NumberField
            integer
            label={t('Noodle Curving')}
            min={NOODLE_CURVING.min}
            max={NOODLE_CURVING.max}
            value={appearance.noodle_curving}
            onchange={(v) => (appearance.noodle_curving = Math.round(v))}
        />
        <FieldHint>{t('How much links curve: 0 draws them straight, 10 curves them most.')}</FieldHint>
        {#each zones as z (z.id)}
            <ColourPicker
                compact
                label={t.node(z.zone)}
                value={appearance.zones[z.id] ?? cssHex(zoneColour(z.id)).slice(0, 7)}
                onchange={(c) => (appearance.zones = { ...appearance.zones, [z.id]: c.slice(0, 7).toLowerCase() })}
            />
        {/each}
    </PrefFields>
</PrefSection>
</PrefTab>
{#if resetting}
    <ConfirmDialog
        open
        variant="danger"
        title={t('Reset every Themes setting?')}
        description={tip('The theme, light or dark, the colours, every background (the sign-in screen’s too), Noodle Curving, the zones’ colours and the maximized area’s outline go back as JIG ships them.')}
        confirm_label={t('Reset All')}
        onconfirm={reset}
        oncancel={() => (resetting = false)}
        onclose={() => (resetting = false)}
    />
{/if}

