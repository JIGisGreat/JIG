/* What the publish page drew, taken for the engine to write into a site
   (docs/library/sites/publishing.md#publishing-a-page): the page's HTML with no script, the CSS
   rules it uses, and the files from JIG it names. Each file is a hole in the HTML and the CSS
   (`__jig_asset_<n>__`, its place in `assets`), which the engine fills with the file's name in the
   site, so the page needn't hash anything. */

export interface Published {
	html: string;
	css: string;
	/** Its theme's stylesheet, apart, so the pages drawn in one theme share it. */
	theme: string;
	/** Each file: its type and its bytes, in base64. */
	assets: { type: string; data: string }[];
	/** The components a reader can't use yet. */
	still: string[];
	lang: string;
}

/** A selector's states, which the page isn't in as it's drawn (`:hover`), and its parts that
    aren't elements (`::before`): taken off before asking whether the page has what's left. */
const STATES = /::?(?:-[a-z]+-)?(?:hover|focus|focus-visible|focus-within|active|checked|visited|target|before|after|marker|placeholder|selection|backdrop|first-line|first-letter|file-selector-button|placeholder-shown|autofill|[a-z-]*scrollbar[a-z-]*)(?![\w-])/g;
/** The classes the site's script moves (engine/jig/sites/moves.js): an Accordion's open section,
    a tab chosen, a Choice's option chosen, taken off as states are, so their rules are kept
    though nothing is in them as it's drawn. */
const MOVED = /\.(?:is-open|is-active|is-checked|sc-selected)(?![\w-])/g;
const URLS = /url\(\s*(['"]?)([^'")]+)\1\s*\)/g;

/** A selector list's selectors, split at its commas but not those inside brackets. */
function selectors(list: string): string[] {
	const out: string[] = [];
	let depth = 0, from = 0;
	for (let i = 0; i < list.length; i++) {
		const ch = list[i];
		if (ch === '(' || ch === '[') depth++;
		else if (ch === ')' || ch === ']') depth--;
		else if (ch === ',' && depth === 0) {
			out.push(list.slice(from, i));
			from = i + 1;
		}
	}
	out.push(list.slice(from));
	return out.map((s) => s.trim()).filter(Boolean);
}

/** Takes the page's HTML, CSS and files from `root`, as drawn, and its theme's rules, `theme`,
    which are in the page's `<style id="jig-theme">`. */
export async function snapshot(root: HTMLElement, still: string[], theme: string): Promise<Published> {
	const files: string[] = [];
	const hole = (href: string, base: string): string | null => {
		let url: URL;
		try {
			url = new URL(href, base);
		} catch {
			return null;
		}
		// What's JIG's own is copied; a picture from the web stays a link.
		if (url.protocol !== 'data:' && url.origin !== location.origin) return url.href;
		const at = files.indexOf(url.href);
		return `__jig_asset_${at >= 0 ? at : files.push(url.href) - 1}__`;
	};
	const urls = (text: string, base: string) => text.replace(URLS, (all, _q, href: string) => {
		const to = hole(href.trim(), base);
		return to ? `url("${to}")` : all;
	});

	// Copied into a document of its own, which loads nothing: a picture's hole set as its `src`
	// isn't fetched.
	const copy = document.implementation.createHTMLDocument('').importNode(root, true) as HTMLElement;
	// A chart drawn on a canvas, as a picture of it; a background effect's is left empty, for the
	// site's script to draw (docs/library/sites/publishing.md#background-effects).
	const canvases = [...copy.querySelectorAll('canvas')];
	[...root.querySelectorAll('canvas')].forEach((c, i) => {
		if (c.closest('[data-jig-effect]')) return;
		const img = document.createElement('img');
		const r = c.getBoundingClientRect();
		try {
			img.src = c.toDataURL('image/png');
		} catch {
			return;
		}
		img.className = c.className;
		img.alt = '';
		img.setAttribute('style', `${c.getAttribute('style') ?? ''}; width: ${r.width}px; height: ${r.height}px`);
		canvases[i]?.replaceWith(img);
	});
	// What's typed and checked, which the page holds as properties, as attributes.
	const fields = [...copy.querySelectorAll('input, textarea, select')];
	[...root.querySelectorAll('input, textarea, select')].forEach((f, i) => {
		const to = fields[i];
		if (f instanceof HTMLInputElement && to instanceof HTMLInputElement) {
			if (f.type === 'checkbox' || f.type === 'radio') to.toggleAttribute('checked', f.checked);
			else if (f.type !== 'password' && f.type !== 'file') to.setAttribute('value', f.value);
		} else if (f instanceof HTMLTextAreaElement && to instanceof HTMLTextAreaElement) {
			to.textContent = f.value;
		} else if (f instanceof HTMLSelectElement && to instanceof HTMLSelectElement) {
			[...to.options].forEach((o, j) => o.toggleAttribute('selected', !!f.options[j]?.selected));
		}
	});
	copy.querySelectorAll('script, noscript, template').forEach((el) => el.remove());
	// What's drawn closed (a tab not chosen, a section shut), hidden until the site's script shows it.
	copy.querySelectorAll('[data-closed]').forEach((el) => {
		el.removeAttribute('data-closed');
		el.setAttribute('hidden', '');
	});
	for (const el of [copy, ...copy.querySelectorAll('*')]) {
		for (const a of [...el.attributes]) {
			if (a.name.startsWith('on') || a.name === 'contenteditable') el.removeAttribute(a.name);
		}
		for (const name of ['src', 'poster']) {
			const v = el.getAttribute(name);
			if (v) el.setAttribute(name, hole(v, location.href) ?? v);
		}
		const style = el.getAttribute('style');
		if (style?.includes('url(')) el.setAttribute('style', urls(style, location.href));
	}
	const html = copy.outerHTML;

	// The rules the page uses: those selecting something on it, in what holds them.
	const used = (list: string): boolean => selectors(list).some((s) => {
		const bare = s.replace(STATES, '').replace(MOVED, '').trim();
		if (!bare || /^(?:\*|html|body|:root)$/.test(bare)) return true;
		try {
			for (const el of document.querySelectorAll(bare)) {
				if (el === document.documentElement || el === document.body || root.contains(el)) return true;
			}
			return false;
		} catch {
			return true; // one the browser can't ask about is kept
		}
	});
	const faces: CSSFontFaceRule[] = [];
	const frames: CSSKeyframesRule[] = [];
	const kept = (rules: CSSRuleList, base: string): string[] => {
		const out: string[] = [];
		for (const r of rules) {
			if (r instanceof CSSStyleRule) {
				if (used(r.selectorText)) out.push(urls(r.cssText, base));
			} else if (r instanceof CSSFontFaceRule) faces.push(r);
			else if (r instanceof CSSKeyframesRule) frames.push(r);
			else if (r instanceof CSSImportRule) {
				if (r.styleSheet) out.push(...sheet(r.styleSheet));
			} else if (r instanceof CSSPageRule) continue;
			else if (r instanceof CSSGroupingRule) {
				const inner = kept(r.cssRules, base);
				if (inner.length) out.push(`${r.cssText.slice(0, r.cssText.indexOf('{'))}{\n${inner.join('\n')}\n}`);
			} else out.push(r.cssText);
		}
		return out;
	};
	const sheet = (s: CSSStyleSheet): string[] => {
		try {
			return kept(s.cssRules, s.href ?? location.href);
		} catch {
			return []; // another site's, which can't be read
		}
	};
	const rules = [...document.styleSheets].filter((s) => (s.ownerNode as Element | null)?.id !== 'jig-theme').flatMap(sheet);
	const text = rules.join('\n') + html + theme;
	for (const f of faces) {
		const family = f.style.getPropertyValue('font-family').replace(/^["']|["']$/g, '');
		if (family && text.includes(family)) rules.push(urls(f.cssText, f.parentStyleSheet?.href ?? location.href));
	}
	for (const k of frames) if (text.includes(k.name)) rules.push(k.cssText);

	const assets = await Promise.all(files.map(async (href) => {
		const blob = await (await fetch(href)).blob();
		const read = await new Promise<string>((done, failed) => {
			const r = new FileReader();
			r.onload = () => done(String(r.result));
			r.onerror = () => failed(r.error);
			r.readAsDataURL(blob);
		});
		return { type: blob.type, data: read.slice(read.indexOf(',') + 1) };
	}));
	// Hidden stays hidden, whatever display a rule gives what's closed.
	rules.unshift('[hidden] { display: none !important; }');
	return { html, css: rules.join('\n'), theme, assets, still, lang: document.documentElement.lang || 'en' };
}
