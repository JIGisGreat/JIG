/* Narrowing the command palette (docs/editors/window/commands.md#command-palette): a word and a
   colon before the search, `agent: garden` or `commands:`, keeps to one kind of thing or to the
   menus' commands. The words are the kinds' names, singular or plural, in the user's language
   and in English. Without one, or with a word that names nothing, it searches everything. */

/** What's searched: the menus' commands, what's been made (one kind, or every one), and for what. */
export interface Narrowed {
	query: string;
	commands: boolean;
	/** The one kind of thing searched, or null for every kind. */
	kind: string | null;
	/** What's been made is searched: not when narrowed to the commands. */
	made: boolean;
}

/** The word that keeps to the menus' commands, beside the kinds' in `words`. */
export const COMMANDS = '*commands';

/** `words` maps each word (lower case) to a kind, or to `COMMANDS`. */
export function narrowed(query: string, words: ReadonlyMap<string, string>): Narrowed {
	const m = /^\s*([^:]{1,40}):(.*)$/s.exec(query);
	const kind = m ? words.get(m[1].trim().toLocaleLowerCase().replace(/\s+/g, ' ')) : undefined;
	if (m && kind !== undefined) {
		const commands = kind === COMMANDS;
		return { query: m[2].trim(), commands, kind: commands ? null : kind, made: !commands };
	}
	return { query: query.trim(), commands: true, kind: null, made: true };
}
