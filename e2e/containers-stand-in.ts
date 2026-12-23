/* A Docker of the browser suite's own for the Containers editor's tests (containers.spec.ts,
   container-console.spec.ts): the suite's engine has containers off (`JIG_CONTAINERS=0`), so
   these stand in for its `/api/containers/…` and its events socket in the page. */

import type { Page, Route } from '@playwright/test';
import { expect, openLayout } from './fixtures.ts';

export async function openContainers(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Containers', exact: true }).click();
	await expect(page.getByRole('toolbar', { name: 'Containers header' })).toBeVisible();
}

export const container = (n: number, extra: Record<string, unknown> = {}) => ({
	id: `${n}`.padStart(64, 'c'),
	short_id: `${n}`.padStart(12, 'c'),
	name: `svc-${String(n).padStart(3, '0')}`,
	state: n % 2 ? 'running' : 'exited',
	status: n % 2 ? 'Up 2 hours' : 'Exited (0) 1 hour ago',
	image: 'nginx:latest',
	image_id: 'sha256:1',
	created: '2026-11-20T10:00:00Z',
	ips: [{ network: 'site_default', ip: `172.18.0.${n % 250}` }],
	ports: [],
	project: n < 3 ? 'site' : '',
	service: '',
	own: false,
	// svc-003 runs, but its image has no shell (as Portainer's has none).
	shell: n % 2 ? n !== 3 : null,
	...extra
});

/** A Docker of the test's own behind `/api/containers/…`: 300 containers, JIG's own first, two
    images and a volume, every request kept in `seen`; pruning volumes asks to be confirmed. */
export async function standIn(page: Page): Promise<string[]> {
	const seen: string[] = [];
	const containers = [container(0, { name: 'jig', own: true, state: 'running', project: 'site' }), ...Array.from({ length: 299 }, (_, i) => container(i + 1))];
	const images = [
		{ id: 'sha256:1', short_id: '111111111111', tags: ['nginx:latest'], size: 190_000_000, created: '2026-11-01T00:00:00Z', containers: 300, in_use: true },
		{ id: 'sha256:2', short_id: '222222222222', tags: [], size: 5_000_000, created: '2026-10-01T00:00:00Z', containers: 0, in_use: false }
	];
	const volumes = [{ name: 'pgdata', driver: 'local', mountpoint: '/var/lib/docker/volumes/pgdata/_data', scope: 'local', created: null, project: '', containers: 0, in_use: false }];
	await page.route(/\/api\/containers\//, async (route: Route) => {
		const req = route.request();
		const url = new URL(req.url());
		const path = url.pathname.replace('/api/containers/', '');
		seen.push(`${req.method()} ${path}${url.search}${req.postData() ? ` ${req.postData()}` : ''}`);
		if (path === 'status')
			return route.fulfill({ json: { available: true, enabled: true, why: null, why_said: null, socket: '/var/run/docker.sock', source: 'docker', tried: [], kind: 'docker', name: 'Docker Engine - Community', version: '27.3.1', api_version: '1.47', own: containers[0].id } });
		if (path === 'pulls') return route.fulfill({ json: { pulls: [] } });
		const page_of = (items: unknown[]) => {
			const offset = Number(url.searchParams.get('offset') ?? 0);
			const limit = Number(url.searchParams.get('limit') ?? 50);
			return { items: items.slice(offset, offset + limit), total: items.length, offset, limit, counts: { all: items.length }, stacks: { site: { containers: 3, running: 2 } } };
		};
		if (req.method() === 'GET' && path === 'containers') return route.fulfill({ json: page_of(containers) });
		if (req.method() === 'GET' && path === 'images') return route.fulfill({ json: page_of(images) });
		if (req.method() === 'GET' && path === 'volumes') return route.fulfill({ json: page_of(volumes) });
		if (req.method() === 'GET' && path === 'networks') return route.fulfill({ json: page_of([]) });
		const image = path.match(/^images\/(.+)$/);
		if (req.method() === 'GET' && image) {
			const i = images.find((x) => x.id === decodeURIComponent(image[1]));
			return i ? route.fulfill({ json: { ...i, inspect: { Os: 'linux', Architecture: 'amd64' } } }) : route.fulfill({ status: 404, json: { detail: 'There’s no image' } });
		}
		const one = path.match(/^containers\/([^/]+)$/);
		if (req.method() === 'GET' && one) {
			const c = containers.find((x) => x.id === one[1]);
			return c ? route.fulfill({ json: { ...c, inspect: { Config: { Env: ['A=1'] } } } }) : route.fulfill({ status: 404, json: { detail: 'There’s no container' } });
		}
		const acted = path.match(/^containers\/([^/]+)\/(\w+)$/);
		if (acted) {
			const c = containers.find((x) => x.id === acted[1])!;
			c.state = acted[2] === 'stop' ? 'exited' : 'running';
			return route.fulfill({ json: { id: c.id, name: c.name, changed: true } });
		}
		if (path === 'volumes/prune') {
			const body = req.postDataJSON() as { confirm?: boolean };
			if (!body.confirm) return route.fulfill({ status: 409, json: { detail: { message: 'Pruning deletes every unused volume’s data: confirm it first', code: 'confirm' } } });
			return route.fulfill({ json: { deleted: ['pgdata'], reclaimed: 7 } });
		}
		return route.fulfill({ status: 404, json: { detail: `not stood in for: ${path}` } });
	});
	return seen;
}

/** The window's events socket passed through, with what the page tells the engine kept in
    `told` and `send` to announce as the engine would. */
export async function events(page: Page): Promise<{ told: { logs?: string[] }[]; send: (m: object) => void }> {
	const told: { logs?: string[] }[] = [];
	let route: import('@playwright/test').WebSocketRoute | undefined;
	await page.routeWebSocket(/\/api\/events(\?|$)/, (ws) => {
		const server = ws.connectToServer();
		ws.onMessage((m) => {
			const said = typeof m === 'string' ? JSON.parse(m) : null;
			if (said?.type === 'containers') told.push(said);
			server.send(m);
		});
		route = ws;
	});
	return { told, send: (m) => route!.send(JSON.stringify({ type: 'changed', what: 'containers', ...m })) };
}
