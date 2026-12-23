/* Whether a menu, pop-over, picker, dialog or drawer is open. Esc closes it, and only it, as
   Blender's closes only a pop-up, so an editor's own Esc (selecting nothing, leaving Edit mode,
   stopping a run) leaves the key alone while one is open (H84). Asked of the page rather than
   of the key, as an editor's window listener may hear the key before the pop-up's does; the one
   it closes is still on the page while the key is sent. Each class is the pop-up's alone: one
   anything else on the page has (CodeMirror's `.cm-panel`, the Places panel's `.pp`) would
   leave Esc to nothing while it's shown. */

/** Every pop-up's panel, each its own class; the window's sounds hear them come and go too
    (`app/sounds/interactions.svelte.ts`). */
export const OVERLAYS = [
	'.pm', // PopupMenu
	'.mega', // MegaMenu
	'.pie', // PieMenu
	'.popover-panel', // Popover
	'.dropdown-panel', // Dropdown
	'.split-panel', // SplitButton
	'.fbn-panel', // FilterButton
	'.ctxm-panel', // ContextMenu
	'.picker-panel', // PickerPanel
	'.ph-panel', // PhoneInput's countries
	'.modal-overlay', // Modal
	'.cd-overlay', // ConfirmDialog
	'.ad-overlay', // AlertDialog, whose panel is the alertdialog below
	'.drawer-backdrop', // Drawer
	'.notifications-panel', // NotificationsPanel
	'.cp-dialog:popover-open', // CommandPalette, kept on the page while closed
	'[role="alertdialog"]'
].join(', ');

export function overlayOpen(): boolean {
	return !!document.querySelector(OVERLAYS);
}
