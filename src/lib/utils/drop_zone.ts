/** Where a drag over a row in a tree would drop: onto its top or bottom puts it before or after
    the row, onto its middle inside it, when the row can hold others (`nests`). Used by the Tasks
    list and the Layout Editor's component tree. */

export type DropZone = 'before' | 'inside' | 'after';

export function dropZone(e: DragEvent, nests: boolean): DropZone {
	const box = (e.currentTarget as HTMLElement).getBoundingClientRect();
	const y = (e.clientY - box.top) / box.height;
	if (!nests) return y < 0.5 ? 'before' : 'after';
	return y < 0.28 ? 'before' : y > 0.72 ? 'after' : 'inside';
}
