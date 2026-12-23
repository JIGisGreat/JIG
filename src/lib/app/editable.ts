/** Whether a right-click or a middle click is on a text field, which keeps the browser's own
 * behaviour: its menu, for copy, paste and spelling, and the primary selection's paste
 * (docs/editors/window/commands.md#context-menus). Its own module, as the sign-in pages use it too.
  * */
export function editable(target: EventTarget | null): boolean {
	const el = target as HTMLElement | null;
	return !!el?.closest?.('input, textarea, select, [contenteditable=""], [contenteditable="true"]');
}
