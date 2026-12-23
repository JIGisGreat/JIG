/* The editors that show content take it from a dashboard's wires
   (docs/editors/dashboard/placements.md#area-widgets): each one's module says how it shows what an
   input gives it (`opensContent`, `app/editor-sockets.ts`), so they're loaded before a wire gives
   one, whether the editor's been shown yet or not. */

import '#lib/editors/document/documents.svelte.ts';
import '#lib/editors/image/image-space.svelte.ts';
import '#lib/editors/spreadsheet/sheets.svelte.ts';
import '#lib/editors/text/texts.svelte.ts';
import '#lib/editors/video/video-space.svelte.ts';
import '#lib/editors/view3d/view3d-space.svelte.ts';
