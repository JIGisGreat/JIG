/* Search by meaning in the editor's lists: the Chats editor's and the Docs editor's, both asking the
   engine for what's near the text's embedding (docs/ai/context.md#search-by-meaning). */

/** How near something must be to be listed by meaning: a cosine distance, 0 the same. */
export const NEAR = 0.45;
