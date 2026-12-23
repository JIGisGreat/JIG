/* A published page's forms (docs/library/sites/forms.md#forms): each Form on the page
   (form[data-jig-form]) is sent to the public server once its browser has done a little work.
   As the page opens it asks the server for a challenge (../_form), and on sending finds a number
   whose SHA-256, after the challenge, starts with the bits of zero the server asks, then sends
   the form as a plain POST, naming the page it's on. The server sends the visitor back to the
   page, to the form's message (#jig-sent-<id>), or on to the page its form names. Its own
   SHA-256, since the browser's is only offered on https. Copied into a site's assets/ by the
   engine, named by its contents, and linked from the pages that have a Form. */
(function () {
	'use strict';
	var me = document.currentScript;
	if (!me) return;
	var top = new URL('../', me.src);
	var sendTo = new URL('_form', top).href;
	// How soon after its challenge a form may go, with a little to spare, and how long a
	// challenge is good for here (the server's is two hours), in milliseconds.
	var SOONEST = 3500;
	var KEPT = 90 * 60 * 1000;

	var K = new Uint32Array([
		0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
		0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
		0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
		0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
		0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
		0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
		0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
		0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
	]);
	var m = new Uint32Array(64);

	/** The first 32 bits of the SHA-256 of a text of ASCII characters, as the challenge and the
	    number are. */
	function first(text) {
		var n = text.length;
		var size = ((n + 8) >> 6) * 16 + 16;
		var w = new Uint32Array(size);
		for (var i = 0; i < n; i++) w[i >> 2] |= (text.charCodeAt(i) & 0xff) << (24 - (i & 3) * 8);
		w[n >> 2] |= 0x80 << (24 - (n & 3) * 8);
		w[size - 1] = n * 8;
		var h = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
		for (var b = 0; b < size; b += 16) {
			for (var t = 0; t < 64; t++) {
				if (t < 16) {
					m[t] = w[b + t];
				} else {
					var x = m[t - 15], y = m[t - 2];
					var s0 = ((x >>> 7) | (x << 25)) ^ ((x >>> 18) | (x << 14)) ^ (x >>> 3);
					var s1 = ((y >>> 17) | (y << 15)) ^ ((y >>> 19) | (y << 13)) ^ (y >>> 10);
					m[t] = m[t - 16] + s0 + m[t - 7] + s1;
				}
			}
			var a = h[0], c1 = h[1], c2 = h[2], d = h[3], e = h[4], f = h[5], g = h[6], k = h[7];
			for (t = 0; t < 64; t++) {
				var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
				var t1 = (k + S1 + ((e & f) ^ (~e & g)) + K[t] + m[t]) | 0;
				var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
				var t2 = (S0 + ((a & c1) ^ (a & c2) ^ (c1 & c2))) | 0;
				k = g; g = f; f = e; e = (d + t1) | 0; d = c2; c2 = c1; c1 = a; a = (t1 + t2) | 0;
			}
			h[0] = (h[0] + a) | 0; h[1] = (h[1] + c1) | 0; h[2] = (h[2] + c2) | 0; h[3] = (h[3] + d) | 0;
			h[4] = (h[4] + e) | 0; h[5] = (h[5] + f) | 0; h[6] = (h[6] + g) | 0; h[7] = (h[7] + k) | 0;
		}
		return h[0] >>> 0;
	}

	function later(ms) {
		return new Promise(function (done) { setTimeout(done, ms); });
	}

	/** The number that proves the work on `token`, found a few thousand tries at a time so the
	    page keeps answering. */
	function solve(token, bits) {
		var shift = 32 - bits;
		var nonce = 0;
		return new Promise(function (done) {
			(function some() {
				for (var end = nonce + 4000; nonce < end; nonce++) {
					if (first(token + ':' + nonce) >>> shift === 0) return done(String(nonce));
				}
				setTimeout(some, 0);
			})();
		});
	}

	function ask() {
		return fetch(sendTo, { cache: 'no-store', credentials: 'omit' })
			.then(function (r) { return r.ok ? r.json() : Promise.reject(new Error(String(r.status))); })
			.then(function (d) {
				var bits = Math.max(1, Math.min(24, Number(d.bits) || 18));
				return { token: String(d.token || ''), bits: bits, at: Date.now() };
			});
	}

	// The page's address in the site, as the site's pages name it: …/index.html is its folder's.
	var page = ('/' + decodeURI(location.pathname).slice(decodeURI(top.pathname).length)).replace(/(^|\/)index\.html$/, '$1');

	var forms = document.querySelectorAll('form[data-jig-form]');
	Array.prototype.forEach.call(forms, function (form) {
		var id = form.getAttribute('data-jig-form') || '';
		var asked = ask();
		asked.catch(function () {});
		var sending = false;
		var button = form.querySelector('[type="submit"]');

		function put(name, value) {
			var field = form.querySelector('input[name="' + name + '"]');
			if (field) field.value = value;
		}

		function busy(on) {
			sending = on;
			form.toggleAttribute('aria-busy', on);
			if (button) button.disabled = on;
		}

		form.addEventListener('submit', function (e) {
			e.preventDefault();
			if (sending) return;
			busy(true);
			asked
				.then(function (c) { return Date.now() - c.at > KEPT ? (asked = ask()) : c; })
				.then(function (c) {
					return later(Math.max(0, c.at + SOONEST - Date.now()))
						.then(function () { return solve(c.token, c.bits); })
						.then(function (nonce) {
							put('_jig_page', page);
							put('_jig_token', c.token);
							put('_jig_nonce', nonce);
							// As attributes: a field named action or method hides the properties.
							form.setAttribute('action', sendTo);
							form.setAttribute('method', 'post');
							HTMLFormElement.prototype.submit.call(form);
						});
				})
				.catch(function () {
					asked = ask();
					asked.catch(function () {});
					busy(false);
					location.hash = 'jig-failed-' + id;
				});
		});
	});
})();
