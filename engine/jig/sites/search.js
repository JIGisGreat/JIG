/* A published page's search (docs/library/sites/posts.md#search): the one script a site runs. Each
   Search on the page ([data-jig-search]) lists the posts whose title, tags or summary have every
   word typed, from the site's index (search.json, beside its pages; a language's beside its home,
   fr/search.json, as the Search names it), read once, on the first search. It writes only text and links within the site, never HTML. Copied into a site's
   assets/ by the engine, named by its contents, and linked from the pages that have a Search. */
(function () {
	'use strict';
	var me = document.currentScript;
	if (!me) return;
	var top = new URL('../', me.src);
	var asked = {};
	// A page's language's index, beside its language's home (fr/search.json), as its Search names it.
	var FILE = /^([a-z0-9-]+\/)?search\.json$/;

	function index(file) {
		if (!FILE.test(file)) file = 'search.json';
		if (!asked[file]) {
			asked[file] = fetch(new URL(file, top))
				.then(function (r) { return r.ok ? r.json() : { posts: [] }; })
				.then(function (d) { return Array.isArray(d.posts) ? d.posts : []; })
				.catch(function () { return []; });
		}
		return asked[file];
	}

	function words(text) {
		return String(text || '').toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '')
			.split(/[^\p{L}\p{N}]+/u).filter(Boolean);
	}

	/** How well a post matches: every word typed starts a word of it, its title's counting most. */
	function score(post, typed) {
		var title = words(post.title);
		var tags = words((post.tags || []).join(' '));
		var summary = words(post.summary);
		var total = 0;
		for (var i = 0; i < typed.length; i++) {
			var w = typed[i];
			var starts = function (x) { return x.indexOf(w) === 0; };
			var n = (title.some(starts) ? 3 : 0) + (tags.some(starts) ? 2 : 0) + (summary.some(starts) ? 1 : 0);
			if (!n) return 0;
			total += n;
		}
		return total;
	}

	function filled(sample, post) {
		var row = sample.cloneNode(true);
		row.hidden = false;
		var a = row.querySelector('a');
		if (a) a.href = new URL(String(post.address || '/').replace(/^\/+/, ''), top).href;
		var title = row.querySelector('[data-jig-title]');
		if (title) title.textContent = post.title || post.address || '';
		var summary = row.querySelector('[data-jig-summary]');
		if (summary) summary.textContent = post.summary || '';
		return row;
	}

	var boxes = document.querySelectorAll('[data-jig-search]');
	Array.prototype.forEach.call(boxes, function (box) {
		var input = box.querySelector('input');
		var list = box.querySelector('[data-jig-results]');
		var sample = list && list.querySelector('[data-jig-sample]');
		var none = list && list.querySelector('[data-jig-none]');
		if (!input || !list || !sample) return;
		sample.remove();
		if (none) none.remove();
		var timer = 0;
		var shown = 0;
		function show() {
			var typed = words(input.value);
			var mine = ++shown;
			if (!typed.length) {
				list.replaceChildren();
				list.hidden = true;
				return;
			}
			index(box.getAttribute('data-jig-search') || '').then(function (posts) {
				if (mine !== shown) return;
				var found = posts
					.map(function (p) { return [p, score(p, typed)]; })
					.filter(function (pair) { return pair[1] > 0; })
					.sort(function (a, b) { return b[1] - a[1]; })
					.slice(0, 20)
					.map(function (pair) { return filled(sample, pair[0]); });
				if (!found.length && none) found = [none.cloneNode(true)];
				list.replaceChildren.apply(list, found);
				list.hidden = false;
			});
		}
		input.addEventListener('input', function () {
			clearTimeout(timer);
			timer = setTimeout(show, 150);
		});
	});
})();
