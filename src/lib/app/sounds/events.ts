/* What the window hears that makes a sound (docs/editors/window/tray.md#sounds), from the engine's
   event socket, one listener each: runs the user asked for that finished or failed (a chat's
   reply too), what an automation asks to be told, reminders, an agent asking to use a tool, and a
   model's download or conversion finishing; and a workflow's Play Sound, the `sound` window event
   for this tab or every one. The tray's new notifications and a workflow's Notify make theirs
   where they're toasted (`tray/tray.svelte.ts`), which knows which are new, the sound a Notify
   names in place of a notification's. Imported once by the window. */

import { CLIENT_ID, onDataChange, onNotice, onReminder, onRunEnded, onWindowEvent } from '../engine.svelte.ts';
import { toldAsEnded } from '../asked.ts';
import { asked } from '../outcomes.svelte.ts';
import { isSound } from './library.ts';
import { playEvent } from './player.ts';

onRunEnded((r) => {
	// A viewer run is a development action, and a dashboard's or a widget's data isn't asked for.
	if (r.viewer || !asked(r)) return;
	const ok = r.status === 'succeeded';
	if (!ok) playEvent('failed');
	else playEvent(r.source?.kind === 'chat' ? 'reply' : 'finished');
});

// An automation tells as its Notify setting asks. A task's failure is heard as its run ends, not
// again from its notice; a task that couldn't run, from its notice.
onNotice((e) => {
	if (!toldAsEnded(e)) playEvent(e.level === 'error' ? 'failed' : e.outcome === 'succeeded' ? 'finished' : 'notification');
});

onReminder(() => playEvent('notification'));

onDataChange((c) => {
	if (c.what === 'approvals' && c.action === 'asked') playEvent('approval');
	else if (c.what === 'models' && c.finished) playEvent('download');
});

// A workflow's Play Sound: in the window its run or request came from, or every one.
onWindowEvent((m) => {
	if (m.type === 'sound' && (!m.window || m.window === CLIENT_ID) && isSound(m.sound)) playEvent('workflow', m.sound);
});
