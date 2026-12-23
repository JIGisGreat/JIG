/* The front matter that names the document a Markdown was made from
   (docs/editors/text-editor/files.md#save-as-document): read, worked out from the Markdown's
   folder, and written, as Edit as Markdown writes it. Plain, so `npm run test:editor` tests it
   (document-front.test.ts). */

/** What's written: what Edit as Markdown edits. */
export const WRITTEN = ['docx', 'odt'];
/** A template for each, as Write Document takes them. */
export const TEMPLATES = ['.docx', '.dotx', '.odt', '.ott'];

const FRONT = /^---\r?\n([\s\S]*?)\r?\n?---\r?\n/;
const NAMED = /^document:[ \t]*(.+?)[ \t]*$/m;
// As the engine writes a name unquoted (`document_writing._PLAIN`).
const PLAIN = /^[\p{L}\p{N}_](?:[\p{L}\p{N}_ .()/-]*[\p{L}\p{N}_)])?$/u;

export const extOf = (path: string) => path.split('.').pop()?.toLowerCase() ?? '';

/** The document a Markdown at `path` names in its front matter, its path worked out from the
    Markdown's folder, or null when it names none Save as Document writes. */
export function documentNamed(content: string, path: string | null): string | null {
	if (!path) return null;
	const named = NAMED.exec(FRONT.exec(content)?.[1] ?? '')?.[1];
	if (!named) return null;
	let relative = named;
	if (named.startsWith('"')) {
		try {
			relative = JSON.parse(named) as string;
		} catch {
			return null;
		}
	} else if (/^'.*'$/.test(named)) relative = named.slice(1, -1).replaceAll("''", "'");
	if (!WRITTEN.includes(extOf(relative))) return null;
	if (/^([\\/~]|[A-Za-z]:)/.test(relative)) return relative;
	const sep = path.includes('/') ? '/' : '\\';
	const parts = path.split(sep).slice(0, -1);
	for (const part of relative.split('/')) {
		if (part === '..') {
			if (parts.length > 1) parts.pop();
		} else if (part && part !== '.') parts.push(part);
	}
	return parts.length === 1 && !parts[0] ? sep : parts.join(sep);
}

/** `path` from `folder`, with `/` between, as the engine names a document; whole when they share
    no root (another drive). */
export function relativeTo(folder: string, path: string): string {
	const from = folder.replaceAll('\\', '/').split('/').filter(Boolean);
	const to = path.replaceAll('\\', '/').split('/').filter(Boolean);
	let same = 0;
	while (same < from.length && same < to.length && from[same] === to[same]) same++;
	if (same === 0 && /^[A-Za-z]:/.test(path)) return path;
	return [...from.slice(same).map(() => '..'), ...to.slice(same)].join('/');
}

/** `content` with its front matter naming `named` (a path from the Markdown's folder), the rest
    of the front matter as it was. */
export function namingDocument(content: string, named: string): string {
	const line = `document: ${PLAIN.test(named) ? named : JSON.stringify(named)}`;
	const front = FRONT.exec(content);
	if (!front) return `---\n${line}\n---\n\n${content}`;
	const inside = NAMED.test(front[1]) ? front[1].replace(NAMED, line) : front[1] ? `${line}\n${front[1]}` : line;
	return `---\n${inside}\n---\n${content.slice(front[0].length)}`;
}
