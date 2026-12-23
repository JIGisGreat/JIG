/* A published page's Theme Switch (docs/library/sites/publishing-basics.md#light-and-dark): on a
   site drawn on both sides of its theme, the page follows the reader's system, and a button marked
   [data-jig-sides] switches it to the other side, remembered in this browser for the site's pages
   (localStorage), set on <html> as data-side before the page is drawn. It changes only that
   attribute, `data-theme` and `color-scheme` on <html> (so the design system's own styles and the
   browser's form fields and scrollbars follow the side shown, as the reader's system changes it
   too) and the buttons' aria-pressed. On a site drawn on both sides it's linked from every page,
   with or without a switch. Copied into a site's assets/ by the engine, named by its
   contents, and linked from the head of the pages that have a switch, as a script that runs as it's
   read rather than once the page is. */
(function () {
	'use strict';

	// The site's own: its pages are all under the folder this script's `assets/` is in, so sites
	// served from one host, each under its own path, don't share the reader's choice.
	var script = document.currentScript;
	var KEY = 'jig-side:' + (script && script.src ? script.src.replace(/[?#].*$/, '').replace(/assets\/[^/]*$/, '') : '');
	var root = document.documentElement;

	function stored() {
		try {
			return localStorage.getItem(KEY);
		} catch (e) {
			return null;
		}
	}

	function now() {
		var set = root.getAttribute('data-side');
		if (set === 'light' || set === 'dark') return set;
		return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
	}

	function mark() {
		var side = now();
		root.setAttribute('data-theme', side);
		root.style.colorScheme = side;
		var dark = String(side === 'dark');
		Array.prototype.forEach.call(document.querySelectorAll('[data-jig-sides]'), function (el) {
			(el.querySelector('button') || el).setAttribute('aria-pressed', dark);
		});
	}

	var was = stored();
	if (was === 'light' || was === 'dark') root.setAttribute('data-side', was);

	document.addEventListener('click', function (e) {
		var button = e.target && e.target.closest ? e.target.closest('[data-jig-sides]') : null;
		if (!button) return;
		var next = now() === 'dark' ? 'light' : 'dark';
		root.setAttribute('data-side', next);
		try {
			localStorage.setItem(KEY, next);
		} catch (err) {
			// A browser that keeps nothing switches for this page alone.
		}
		mark();
	});
	document.addEventListener('DOMContentLoaded', mark);
	// The reader's system changing sides, while they've made no choice of their own.
	if (window.matchMedia) {
		var system = window.matchMedia('(prefers-color-scheme: dark)');
		var follow = function () {
			if (!root.getAttribute('data-side')) mark();
		};
		if (system.addEventListener) system.addEventListener('change', follow);
	}
	// Before the page is drawn, so there's no flash of the wrong side.
	mark();
})();
