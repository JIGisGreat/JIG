/* `npm run release:docs [-- <folder>]`: the docs as a static site, in `docs-site/` or
   the folder named (docs/architecture/deployment/releases.md#the-image). Every page of `docs/` and
   the setup guides (`install/README.md`, the front page, and `install/native.md`), each made an
   HTML page with its links between them kept and its headings given GitHub's anchors, so
   `deployment.md#version` still works. Links to what isn't published, such as the code and the
   `CLAUDE.md` guides, go to it on GitHub. GitHub Pages publishes the folder
   (.github/workflows/pages.yml); nothing in it needs a server of its own. */

import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, isAbsolute, join, posix, relative, resolve } from 'node:path';
import { Marked } from 'marked';

const ROOT = resolve(import.meta.dirname, '../..');
const SITE = join(ROOT, 'docs-site');
const OUT = resolve(process.argv[2] || SITE);
/** Left in the folder, so only a folder this made is ever emptied. */
const MARK = '.jig-docs-site';
/** Where the repository's files are read on GitHub, for links to what isn't a page. */
const SOURCE = 'https://github.com/JIGisGreat/JIG/blob/main/';

/** Why OUT mustn't be emptied, or null. Not the repository, a folder in it or above it, nor the
    home folder or one above it, nor any folder of something else. */
function refused() {
	const within = (folder, inside) =>
		!relative(folder, inside).startsWith('..') && !isAbsolute(relative(folder, inside));
	if (OUT === SITE) return null;
	if (within(ROOT, OUT) || within(OUT, ROOT)) return 'is the repository, in it or above it';
	if (within(OUT, homedir())) return 'is the home folder or above it';
	const kept = existsSync(OUT) && readdirSync(OUT).length && !existsSync(join(OUT, MARK));
	return kept ? "isn't empty and wasn't made by this" : null;
}
const why = refused();
if (why) throw new Error(`${OUT} ${why}: name a new folder, or one this made before.`);

/** Every published page: its source, relative to the repository, and where it goes in the site. */
const pages = new Map([
	['install/README.md', 'index.html'],
	['install/native.md', 'native.html']
]);
for (const file of readdirSync(join(ROOT, 'docs'), { recursive: true })) {
	const path = posix.join('docs', String(file).split('\\').join('/'));
	// The guide to writing them (docs/CLAUDE.md) isn't a page.
	if (path.endsWith('.md') && posix.basename(path) !== 'CLAUDE.md') pages.set(path, path.replace(/^docs\//, '').replace(/\.md$/, '.html'));
}

const escape = (s) =>
	s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

const ENTITIES = { amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'" };

/** GitHub's anchor for a heading, from its rendered HTML: the text lower case, punctuation
    dropped, spaces made hyphens. */
function slug(html, seen) {
	const base = html
		.replace(/<[^>]*>/g, '')
		.replace(/&(amp|lt|gt|quot|#39);/g, (_, name) => ENTITIES[name])
		.toLowerCase()
		.replace(/[^\p{L}\p{N}\s_-]/gu, '')
		.replace(/\s/g, '-');
	const count = seen.get(base) ?? 0;
	seen.set(base, count + 1);
	return count ? `${base}-${count}` : base;
}

/** A Markdown file made a page: links to other pages point at theirs, others at GitHub's. */
function render(source, target) {
	const seen = new Map();
	const md = new Marked({
		gfm: true,
		renderer: {
			heading(token) {
				const text = this.parser.parseInline(token.tokens);
				return `<h${token.depth} id="${slug(text, seen)}">${text}</h${token.depth}>\n`;
			},
			link(token) {
				const text = this.parser.parseInline(token.tokens);
				const href = resolveLink(token.href, source, target);
				return href === null ? text : `<a href="${escape(href)}">${text}</a>`;
			}
		}
	});
	return md.parse(readFileSync(join(ROOT, source), 'utf8'));
}

/** Where a link in `source` goes in the site: the web as it is, a published page as its page,
    anything else in the repository as GitHub shows it, or null for what's outside it. */
function resolveLink(href, source, target) {
	if (/^(https?:|mailto:)/i.test(href)) return href;
	if (href.startsWith('#')) return href;
	const [path, anchor] = href.split('#');
	const file = posix.normalize(posix.join(posix.dirname(source), path));
	const page = pages.get(file);
	if (!page) {
		if (file.startsWith('../') || posix.isAbsolute(file)) return null;
		return `${SOURCE}${file.replace(/\/$/, '')}${anchor ? `#${anchor}` : ''}`;
	}
	const link = posix.relative(posix.dirname(target), page) || posix.basename(page);
	return anchor ? `${link}#${anchor}` : link;
}

function page(title, body, target) {
	const home = posix.relative(posix.dirname(target), 'index.html') || 'index.html';
	const map = posix.relative(posix.dirname(target), 'README.html') || 'README.html';
	return `<!doctype html>
<html lang="en-CA">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title} · JIG</title>
<style>
:root { --bg: #fdfdfc; --fg: #1f2328; --muted: #59636e; --line: #d1d9e0; --code: #f3f4f6; --link: #0b62c4; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #16181c; --fg: #e6e8eb; --muted: #9aa3ad; --line: #30363d; --code: #22262c; --link: #6cb0ff; }
}
body { margin: 0; background: var(--bg); color: var(--fg); font: 16px/1.6 system-ui, sans-serif; }
nav, main { max-width: 860px; margin: 0 auto; padding: 0 16px; }
nav { display: flex; gap: 20px; padding-top: 16px; padding-bottom: 12px; border-bottom: 1px solid var(--line); }
nav strong { margin-right: auto; }
a { color: var(--link); }
main { padding-bottom: 64px; }
h1, h2, h3 { line-height: 1.25; }
h2 { border-bottom: 1px solid var(--line); padding-bottom: 4px; margin-top: 40px; }
code { background: var(--code); border-radius: 4px; padding: 1px 5px; font-size: 0.9em; }
pre { background: var(--code); border-radius: 6px; padding: 12px 16px; overflow-x: auto; }
pre code { padding: 0; }
blockquote { margin: 0; padding: 0 16px; color: var(--muted); border-left: 4px solid var(--line); }
table { display: block; overflow-x: auto; border-collapse: collapse; }
th, td { border: 1px solid var(--line); padding: 6px 12px; vertical-align: top; }
</style>
</head>
<body>
<nav><strong>JIG</strong><a href="${home}">Setting up</a><a href="${map}">The design documents</a></nav>
<main>
${body}</main>
</body>
</html>
`;
}

rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });
writeFileSync(join(OUT, MARK), '');
for (const [source, target] of pages) {
	const body = render(source, target);
	// Already escaped, as the page's heading.
	const title = /<h1[^>]*>(.*?)<\/h1>/.exec(body)?.[1].replace(/<[^>]*>/g, '') ?? target;
	mkdirSync(join(OUT, dirname(target)), { recursive: true });
	writeFileSync(join(OUT, target), page(title, body, target));
}
console.log(`${pages.size} pages in ${OUT}`);
