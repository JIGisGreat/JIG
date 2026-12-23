/* Undo and Redo as menu items, each named by the step it takes
   (docs/editors/window/saving-and-undo.md#undo): the top bar's Edit menu, and a phone's header
   menu, which has no top bar (docs/editors/window/phone.md). */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { history } from './undo.svelte.ts';

export function undoItems(): MenuButtonItem[] {
	const undo = history.steps[history.at - 1];
	const redo = history.steps[history.at];
	return [
		{ id: 'undo', label: undo ? t('Undo {step}', { step: undo.name }) : t('Undo'), icon: 'lucide:undo-2', keys: t('Ctrl+Z', null, 'key'), disabled: !undo, onclick: () => void history.undo() },
		{ id: 'redo', label: redo ? t('Redo {step}', { step: redo.name }) : t('Redo'), icon: 'lucide:redo-2', keys: t('Ctrl+Shift+Z', null, 'key'), disabled: !redo, onclick: () => void history.redo() }
	];
}
