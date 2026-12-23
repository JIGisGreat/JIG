/* What keeps a wall display going (docs/editors/dashboard/wall-display.md): the screen awake,
   and the session in use, so it doesn't end after 30 days of looking without a request. */

/** How often the wall tells the engine it's still there: the session's use is noted at every
    request (docs/architecture/sign-in/sessions.md#sessions). */
export const STILL_HERE_EVERY = 60 * 60 * 1000;

/** Keep the screen awake with the Screen Wake Lock API, where the page is secure (HTTPS, or
    localhost) and the browser has it; taken again whenever the page is shown, as the browser
    lets it go when the page is hidden. Gives what lets it go. */
export function keepAwake(): () => void {
	if (!window.isSecureContext || !('wakeLock' in navigator)) return () => undefined;
	let lock: WakeLockSentinel | null = null;
	let stopped = false;
	const take = async () => {
		if (stopped || document.visibilityState !== 'visible' || (lock && !lock.released)) return;
		try {
			lock = await navigator.wakeLock.request('screen');
			if (stopped) void lock.release();
		} catch {
			// Refused (a low battery, a policy): the screen sleeps as it would.
			lock = null;
		}
	};
	const shown = () => void take();
	document.addEventListener('visibilitychange', shown);
	void take();
	return () => {
		stopped = true;
		document.removeEventListener('visibilitychange', shown);
		void lock?.release().catch(() => undefined);
	};
}

/** Ask the engine something now and then, so the session stays in use while the page is open:
    a session ends after 30 days unused, and a dashboard can be looked at without a request.
    Gives what stops it. */
export function keepSignedIn(every = STILL_HERE_EVERY): () => void {
	const timer = setInterval(() => void fetch('/api/account', { cache: 'no-store' }).catch(() => undefined), every);
	return () => clearInterval(timer);
}
