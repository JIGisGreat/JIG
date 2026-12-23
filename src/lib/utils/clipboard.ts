/* Copying text. The Clipboard API exists only in secure contexts (HTTPS or localhost); over plain
   HTTP at another name the older copy command still works from a click or a key. Reading the
   clipboard has no such fallback: there, pasting is the browser's own (Ctrl+V). */

export async function copyText(text: string): Promise<void> {
	if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(text);
	const area = document.createElement('textarea');
	area.value = text;
	area.style.cssText = 'position: fixed; opacity: 0; pointer-events: none';
	document.body.append(area);
	area.select();
	const ok = document.execCommand('copy');
	area.remove();
	if (!ok) throw new Error('copying is not allowed here');
}

/** Whether a page can read the clipboard (for a Paste menu item). */
export const canReadClipboard = () => typeof navigator.clipboard?.readText === 'function';
