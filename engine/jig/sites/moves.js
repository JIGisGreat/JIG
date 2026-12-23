/* What a visitor can move on a published page (docs/library/sites/forms.md#what-a-visitor-can-use):
   Tabs, Accordions and Carousels, each marked [data-jig-moves] where the publish page drew it,
   and a Switch or a Choice that shows and hides what's bound to it (`shows`).
   Every tab and section is in the page, those not shown `hidden`; this shows and hides them and
   slides a Carousel, reading the design system's own classes (Tabs.svelte, Accordion.svelte,
   SwiperContent.svelte, SwiperControl.svelte). It changes only attributes, classes and where a
   strip is scrolled. Copied into a site's assets/ by the engine, named by its contents, and
   linked from the pages that have one of them. */
(function () {
	'use strict';

	/** Whether `el` is `root`'s own, not one inside another of the same kind within it. */
	function own(el, root) {
		return el.closest('[data-jig-moves]') === root;
	}

	function tab(button) {
		var bar = button.closest('[data-jig-moves="tabs"]');
		if (!bar) return;
		var buttons = Array.prototype.filter.call(bar.querySelectorAll('[role="tab"]'), function (b) { return own(b, bar); });
		var at = buttons.indexOf(button);
		if (at < 0) return;
		buttons.forEach(function (b, i) {
			b.classList.toggle('is-active', i === at);
			b.setAttribute('aria-selected', String(i === at));
		});
		var body = bar.nextElementSibling;
		if (!body) return;
		Array.prototype.forEach.call(body.querySelectorAll(':scope > [data-jig-tab]'), function (p, i) {
			p.hidden = i !== at;
		});
	}

	function setOpen(section, open) {
		section.classList.toggle('is-open', open);
		var trigger = section.querySelector('.accordion-trigger');
		var content = section.querySelector(':scope > .accordion-content');
		if (trigger) trigger.setAttribute('aria-expanded', String(open));
		if (content) content.hidden = !open;
	}

	function section(trigger) {
		var one = trigger.closest('.accordion');
		var root = one && one.parentElement;
		if (!root || root.getAttribute('data-jig-moves') !== 'accordion') return;
		var open = !one.classList.contains('is-open');
		if (open && !root.hasAttribute('data-several')) {
			Array.prototype.forEach.call(root.querySelectorAll(':scope > .accordion'), function (s) {
				if (s !== one) setOpen(s, false);
			});
		}
		setOpen(one, open);
	}

	/** A Carousel's strip, scrolled by its buttons, by touch and by a trackpad. */
	function strip(root) {
		var scroll = root.querySelector('.sc-scroll');
		if (!scroll) return null;
		scroll.style.overflowX = 'auto';
		scroll.style.scrollbarWidth = 'none';
		scroll.style.scrollSnapType = 'x proximity';
		return scroll;
	}

	function buttons(root) {
		return Array.prototype.filter.call(root.querySelectorAll('.sw-btn'), function (b) { return own(b, root); });
	}

	function marked(root, scroll) {
		var bs = buttons(root);
		if (bs.length < 2) return;
		var along = Math.abs(scroll.scrollLeft);
		bs[0].disabled = along <= 1;
		bs[1].disabled = along >= scroll.scrollWidth - scroll.clientWidth - 1;
	}

	function slide(button) {
		var root = button.closest('[data-jig-moves="carousel"]');
		var scroll = root && root.querySelector('.sc-scroll');
		if (!scroll) return;
		var track = scroll.firstElementChild;
		var first = track && track.firstElementChild;
		var gap = track ? parseFloat(getComputedStyle(track).columnGap) || 0 : 0;
		var step = (first ? first.getBoundingClientRect().width : scroll.clientWidth) + gap;
		var back = buttons(root).indexOf(button) === 0;
		var rtl = getComputedStyle(scroll).direction === 'rtl';
		var still = matchMedia('(prefers-reduced-motion: reduce)').matches;
		scroll.scrollBy({ left: (back ? -step : step) * (rtl ? -1 : 1), behavior: still ? 'instant' : 'smooth' });
	}

	/** What a Switch or a Choice holds: on or off, or the option chosen. */
	function held(root) {
		var box = root.querySelector('input[type="checkbox"]');
		if (box) return box.checked;
		var radio = root.querySelector('input[type="radio"]:checked');
		return radio ? radio.value : '';
	}

	/** Shown by a control holding `v`: while it's that value (`data-jig-shown-is`), or while
	    it's on, as the editor converts a value to a yes or no. */
	function shownBy(v, is) {
		if (is !== null) return String(v) === is;
		return typeof v === 'boolean' ? v : ['true', 'on', 'yes', '1'].indexOf(String(v).trim().toLowerCase()) >= 0;
	}

	/** A control changed: its options marked as the design system marks them, and what's bound
	    to it shown or hidden (docs/editors/layout-editor/layout.md#visible). */
	function shows(root) {
		Array.prototype.forEach.call(root.querySelectorAll('label'), function (l) {
			var input = l.querySelector('input[type="radio"]');
			if (!input) return;
			l.classList.toggle(l.classList.contains('sc-item') ? 'sc-selected' : 'is-checked', input.checked);
		});
		var v = held(root);
		var key = root.getAttribute('data-jig-control');
		Array.prototype.forEach.call(document.querySelectorAll('[data-jig-shown-by]'), function (el) {
			if (el.getAttribute('data-jig-shown-by') === key) el.hidden = !shownBy(v, el.getAttribute('data-jig-shown-is'));
		});
	}

	document.addEventListener('change', function (e) {
		var t = e.target instanceof Element ? e.target : null;
		var root = t && t.closest('[data-jig-moves="shows"]');
		if (root) shows(root);
	});

	document.addEventListener('click', function (e) {
		var t = e.target instanceof Element ? e.target : null;
		if (!t) return;
		var b = t.closest('[data-jig-moves="tabs"] [role="tab"]');
		if (b) return tab(b);
		var a = t.closest('[data-jig-moves="accordion"] .accordion-trigger');
		if (a) return section(a);
		var s = t.closest('[data-jig-moves="carousel"] .sw-btn');
		if (s) slide(s);
	});

	Array.prototype.forEach.call(document.querySelectorAll('[data-jig-moves="carousel"]'), function (root) {
		var scroll = strip(root);
		if (!scroll) return;
		scroll.addEventListener('scroll', function () { marked(root, scroll); }, { passive: true });
		marked(root, scroll);
	});
})();
