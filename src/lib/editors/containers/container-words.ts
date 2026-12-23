/* The Containers editor's words and columns (docs/editors/containers/editor.md): each kind's
   name, filter and columns, a container's state, a socket's place and what was found there, and
   how dates, ports and addresses are shown. Read each time they're shown, so in the language
   shown. */

import { engineText, type EngineMessage } from '#lib/app/errors.ts';
import { exact, relative } from '#lib/app/when.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { Container, Kind, Port, Tried } from './containers.svelte.ts';

export const kindLabel = (k: Kind): string =>
	({ containers: t('Containers'), images: t('Images'), networks: t('Networks'), volumes: t('Volumes') })[k];

/** One of a kind: the sidebar's tab and the kind's own menu. */
export const kindOne = (k: Kind): string =>
	({ containers: t('Container'), images: t('Image'), networks: t('Network'), volumes: t('Volume') })[k];

export const KIND_ICONS: Record<Kind, string> = {
	containers: 'lucide:container',
	images: 'lucide:layers',
	networks: 'lucide:network',
	volumes: 'lucide:hard-drive'
};

/** A kind's filter: its choices, by the engine's `show`, the first showing all. */
export function showChoices(k: Kind): { value: string; label: string }[] {
	const all = { value: '', label: t('All') };
	if (k === 'containers') return [all, { value: 'running', label: t('Running') }, { value: 'paused', label: t('Paused') }, { value: 'stopped', label: t('Stopped') }];
	const used = [all, { value: 'used', label: t('In Use') }, { value: 'unused', label: t('Unused') }];
	return k === 'images' ? [...used, { value: 'dangling', label: t('Dangling') }] : used;
}

/** A column: its key, which sorts it when the engine can, its heading and its grid track. */
export interface Column {
	key: string;
	label: string;
	width: string;
	sorts?: boolean;
	align?: 'left' | 'right';
}

export function columnsOf(k: Kind): Column[] {
	if (k === 'containers')
		return [
			{ key: 'name', label: t('Name'), width: 'minmax(9rem, 2fr)', sorts: true },
			{ key: 'state', label: t('State'), width: '6.5rem', sorts: true },
			{ key: 'actions', label: t('Quick Actions'), width: '10.5rem' },
			{ key: 'project', label: t('Stack'), width: 'minmax(5rem, 1fr)', sorts: true },
			{ key: 'image', label: t('Image'), width: 'minmax(7rem, 1.5fr)', sorts: true },
			{ key: 'created', label: t('Created'), width: '6.5rem', sorts: true },
			{ key: 'ip', label: t('IP Address'), width: '7.5rem', sorts: true },
			{ key: 'ports', label: t('Published Ports'), width: 'minmax(6rem, 1fr)', sorts: true },
			{ key: 'cpu', label: t('CPU'), width: '4rem', align: 'right' },
			{ key: 'memory', label: t('Memory'), width: '5.5rem', align: 'right' }
		];
	if (k === 'images')
		return [
			{ key: 'tags', label: t('Tags'), width: 'minmax(10rem, 3fr)', sorts: true },
			{ key: 'id', label: t('ID'), width: '7.5rem' },
			{ key: 'size', label: t('Size'), width: '6rem', sorts: true, align: 'right' },
			{ key: 'created', label: t('Created'), width: '7rem', sorts: true },
			{ key: 'containers', label: t('In Use'), width: '6rem', sorts: true },
			{ key: 'actions', label: '', width: '4.5rem' }
		];
	if (k === 'networks')
		return [
			{ key: 'name', label: t('Name'), width: 'minmax(10rem, 3fr)', sorts: true },
			{ key: 'driver', label: t('Driver'), width: '6rem', sorts: true },
			{ key: 'scope', label: t('Scope'), width: '5rem', sorts: true },
			{ key: 'internal', label: t('Internal'), width: '5rem' },
			{ key: 'containers', label: t('Containers'), width: '6rem', sorts: true },
			{ key: 'created', label: t('Created'), width: '7rem', sorts: true },
			{ key: 'actions', label: '', width: '2.5rem' }
		];
	return [
		{ key: 'name', label: t('Name'), width: 'minmax(10rem, 3fr)', sorts: true },
		{ key: 'driver', label: t('Driver'), width: '6rem', sorts: true },
		{ key: 'project', label: t('Stack'), width: 'minmax(5rem, 1fr)', sorts: true },
		{ key: 'containers', label: t('In Use'), width: '6rem', sorts: true },
		{ key: 'created', label: t('Created'), width: '7rem', sorts: true },
		{ key: 'actions', label: '', width: '2.5rem' }
	];
}

/** A container's state as shown, and its colour. */
export function stateOf(c: Pick<Container, 'state'>): { label: string; tone: 'success' | 'warning' | 'error' | 'none' } {
	const label = ({ running: t('Running'), paused: t('Paused'), exited: t('Exited'), created: t('Created', null, 'state'), restarting: t('Restarting'), dead: t('Dead'), removing: t('Removing') } as Record<string, string>)[c.state] ?? c.state;
	const tone = c.state === 'running' ? 'success' : c.state === 'paused' || c.state === 'restarting' ? 'warning' : c.state === 'dead' ? 'error' : 'none';
	return { label, tone };
}

/** Why Console is off for a container, if it is: it isn't running, it has no shell
    (docs/editors/containers/logs-and-console.md#no-shell), or the Terminal is off by its rule
    (docs/editors/terminal.md#security). */
export function consoleWhy(c: { state: string; shell?: boolean | null } | undefined, terminal: { available: boolean; why: string | null; why_said: EngineMessage | null }): string | undefined {
	if (!terminal.available) return tip('The Terminal is off: {why}', { why: engineText(terminal.why ?? '', terminal.why_said, t.engine) });
	if (c && c.state !== 'running') return tip('It isn’t running: start it first');
	if (c?.shell === false) return tip('This container has no shell; use Run');
	return undefined;
}

/** Why an action can't be done to JIG's own container. */
export const ownWhy = () => tip('This is JIG’s own container: stopping or removing it would stop JIG');

/** A date the engine gave, in words, and in full for a tooltip. */
export function dated(iso: string | null): { text: string; full: string } {
	if (!iso) return { text: '', full: '' };
	const s = Date.parse(iso) / 1000;
	return { text: relative(s), full: exact(s) };
}

export const portText = (p: Port) => `${p.ip && p.ip !== '0.0.0.0' && p.ip !== '::' ? `${p.ip.includes(':') ? `[${p.ip}]` : p.ip}:` : ''}${p.public}→${p.private}/${p.type}`;

/** Ports and addresses each once: Docker lists a port for IPv4 and IPv6 alike. */
export const portsText = (c: Container) => [...new Set(c.ports.map((p) => `${p.public}→${p.private}/${p.type}`))].join(', ');
export const ipText = (c: Container) => c.ips.map((x) => x.ip).join(', ');

/** Where a socket was looked for, as the status names it. */
export const sourceLabel = (source: string): string =>
	({ DOCKER_HOST: 'DOCKER_HOST', docker: t('Docker’s socket'), podman_rootless: t('Rootless Podman’s socket'), podman: t('Podman’s socket, as root') } as Record<string, string>)[source] ?? source;

export const foundLabel = (found: Tried['found']): string =>
	({ ok: t('Found'), missing: t('Not there'), denied: t('Not allowed to open it'), not_socket: t('Not a socket'), unsupported: t('Not a Unix socket: JIG can’t reach it') })[found];
