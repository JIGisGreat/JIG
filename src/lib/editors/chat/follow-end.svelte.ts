/* An attachment for a box that scrolls past a height and grows as text streams into it (the
   sidebar's thinking, what a turn wrote on the way): it keeps the end of the text in view, so a
   long reply is still shown as it's written, unless the reader scrolled up to read it, until they
   scroll back to the end. `watch` reads what makes the box grow. */

import type { Attachment } from 'svelte/attachments';

export function followEnd(watch: () => unknown): Attachment<HTMLElement> {
	return (el) => {
		let following = true;
		const scrolled = () => (following = el.scrollHeight - el.scrollTop - el.clientHeight < 8);
		el.addEventListener('scroll', scrolled, { passive: true });
		$effect(() => {
			watch();
			if (following) el.scrollTop = el.scrollHeight;
		});
		return () => el.removeEventListener('scroll', scrolled);
	};
}
