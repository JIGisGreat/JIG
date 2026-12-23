/* `node scripts/release/index.mjs <releases.json> <site>`: the package index on the docs site
   (docs/architecture/deployment/releases.md#the-package), a simple repository as PEP 503 has it,
   so `uv tool install --index https://docs.jigisgreat.ca/simple/ jig` finds the newest wheel and
   `uv tool upgrade jig` the next. The wheels are attached to the releases on GitHub
   (`package.mjs --publish`); this lists them, from what GitHub's API says of the releases
   (`gh api --paginate --slurp repos/<repository>/releases`), each with its SHA-256 for uv to
   check. Drafts are left out; a test build's wheel is a pre-release by its version, which uv takes
   only when asked for one. Run by the docs' workflow (.github/workflows/pages.yml). */

import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const [from, site] = process.argv.slice(2);
if (!from || !site) {
	console.error('Usage: node scripts/release/index.mjs <releases.json> <site folder>');
	process.exit(1);
}

/** The wheels' names, and where each is, its hash after it. */
const WHEEL = /^jig-[^-]+-py3-none-any\.whl$/;
const escape = (s) =>
	s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

// `--slurp` gives a list of pages, each a list of releases.
const releases = JSON.parse(readFileSync(resolve(from), 'utf8')).flat();
const wheels = [];
for (const release of releases) {
	if (release.draft) continue;
	for (const asset of release.assets ?? []) {
		if (!WHEEL.test(asset.name)) continue;
		const hash = /^sha256:([0-9a-f]{64})$/.exec(asset.digest ?? '')?.[1];
		wheels.push({ name: asset.name, url: hash ? `${asset.browser_download_url}#sha256=${hash}` : asset.browser_download_url });
	}
}
wheels.sort((a, b) => a.name.localeCompare(b.name, 'en', { numeric: true }));

const page = (title, links) => `<!doctype html>
<html>
<head><meta name="pypi:repository-version" content="1.0"><title>${title}</title></head>
<body>
${links.join('<br>\n')}
</body>
</html>
`;

const root = join(resolve(site), 'simple');
mkdirSync(join(root, 'jig'), { recursive: true });
writeFileSync(join(root, 'index.html'), page('Simple index', ['<a href="jig/">jig</a>']));
const links = wheels.map((w) => `<a href="${escape(w.url)}" data-requires-python="&gt;=3.12">${escape(w.name)}</a>`);
writeFileSync(join(root, 'jig', 'index.html'), page('Links for jig', links));
console.log(`${wheels.length} wheels in ${join(root, 'jig', 'index.html')}`);
