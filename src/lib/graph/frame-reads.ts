/* Reads of the page's layout, made together in the next frame: every read first, then every
   write. Each muted node measured its sockets in a frame callback of its own, and the lines it
   drew made the next node's read lay the page out again: muting 1,000 nodes laid it out 1,000
   times (H189). */

interface Job {
	read: () => unknown;
	write: (value: unknown) => void;
}

const jobs = new Set<Job>();
let frame = 0;

function flush(): void {
	frame = 0;
	const now = [...jobs];
	jobs.clear();
	const values = now.map((job) => job.read());
	now.forEach((job, i) => job.write(values[i]));
}

/** `read` in the next frame, with the other reads asked for, then `write` with what it gave,
    after them all; call what's returned to drop it. */
export function readInFrame<T>(read: () => T, write: (value: T) => void): () => void {
	const job: Job = { read, write: write as (value: unknown) => void };
	jobs.add(job);
	if (!frame) frame = requestAnimationFrame(flush);
	return () => void jobs.delete(job);
}
