/* What the window and the wall display (`wall/`) both do as they start: reach the engine and
   load the layout, then follow the look it holds (docs/editors/window/README.md). */

import { loadRegistry, refreshRegistry, registry } from '#lib/graph/registry.svelte.ts';
import { refreshSaved, workflows } from '#lib/graph/workflow.svelte.ts';
import { refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
import { loadThemes, themes } from '#lib/editors/theme/themes.svelte.ts';
import { applyFonts, loadFonts } from '#lib/editors/theme/fonts.svelte.ts';
import { applyReduceMotion, applyUiScale, interfacePrefs } from './interface.svelte.ts';
import { appearance, applyAppearance } from './appearance.svelte.ts';
import { adoptColours, applyAppTheme } from './app-theme.svelte.ts';
import { startProjects } from './project.svelte.ts';
import { layout, loadLayout, loadTemplates } from './layout.svelte.ts';
import { gainOf } from './sounds/prefs.ts';
import { onDataChange } from './engine.svelte.ts';
import { setMasterGain } from '#lib/state/master-volume.ts';

/** The node types, the saved workflows, the library and the layout; `registry.status` says
    whether the engine answered. */
export async function connectWindow(): Promise<void> {
	// First, so the window's requests carry its project from the start.
	startProjects();
	await loadRegistry();
	if (registry.status !== 'ready') return;
	refreshSaved();
	refreshLibrary();
	if (!layout.ready) {
		await loadTemplates();
		try {
			await loadLayout();
		} catch (e) {
			registry.status = 'error';
			registry.error = e instanceof Error ? e.message : String(e);
		}
	}
}

// Back from a restart, the engine's node types may have changed, as everything else may have:
// each store reads itself again on `*`
// (docs/architecture/operations/how-it-works.md#keeping-views-current), and these too.
onDataChange((c) => {
	if (c.what === '*') void refreshRegistry();
});

/** The look the layout holds, and its master volume, followed as they change. Call while a
    component sets up. */
export function followLook(): void {
	// The side shown and the theme (docs/editors/preferences/themes.md).
	$effect(() => applyAppearance());
	$effect(() => applyAppTheme());
	// The fonts added to JIG, for a theme that names them (docs/library/fonts.md).
	$effect(() => applyFonts());

	// The themes, once signed in and the layout's loaded; then the primary and accent picked
	// before themes become one (docs/editors/preferences/themes.md).
	$effect(() => {
		if (layout.ready) void Promise.all([loadThemes(), loadFonts()]);
	});
	$effect(() => {
		if (layout.ready && themes.loaded && (appearance.primary || appearance.accent)) void adoptColours();
	});

	// Resolution Scale (docs/editors/preferences/interface.md): the page's size, and the open
	// workflows' canvases drawn at it.
	$effect(() => {
		applyUiScale();
		const scale = interfacePrefs.ui_scale;
		for (const wf of workflows.open) wf.doc.rescale(scale);
	});

	// Reduce Motion, Preferences' own beside the system's.
	$effect(() => applyReduceMotion());

	// The master volume and Mute, which media players follow too (docs/editors/window/tray.md#sounds).
	$effect(() => setMasterGain(gainOf(interfacePrefs.sounds)));
}
