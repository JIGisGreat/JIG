/* JSON-shaped values as code that reads options and rows takes them (the charts' modules). */

/** An object of JSON's, by its keys. */
export type Obj = Record<string, unknown>;

/** Whether a value is an object, not a list or null. */
export const isObj = (v: unknown): v is Obj => !!v && typeof v === 'object' && !Array.isArray(v);

/** A value that may be one or a list of them as a list; none when it's missing. */
export const list = (v: unknown): unknown[] => (Array.isArray(v) ? v : v === undefined ? [] : [v]);
