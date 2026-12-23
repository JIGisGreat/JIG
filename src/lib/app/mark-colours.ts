/* The design system's palettes (`styles/colours/primitives`) a mark on a surface can be: a
   canvas's note or text (./canvas/notes.svelte.ts) and an annotation's stroke
   (./annotate/strokes.ts), Miro's sticky colours among them. Named with `paletteName`
   (./appearance.svelte.ts). No runes, so `npm run test:editor` can import it. */

export const MARK_COLOURS = ['yellow', 'orange', 'red', 'pink', 'violet', 'blue', 'cyan', 'green', 'grey'] as const;
