/* The Preferences window, opened from Edit › Preferences, and the page or section it's asked to
   show (`page` or `page/section`: the File menu's Restore Defaults opens it at Defaults), taken
   once it's shown; and each page's inner tab, kept for the session. */
export const preferences = $state<{ open: boolean; category: string | null; tabs: Record<string, string> }>({ open: false, category: null, tabs: {} });
