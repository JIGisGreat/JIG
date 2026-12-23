/* A tool's name as it's drawn (docs/architecture/i18n/keys.md#keys): a node's is its type's English
   name, which the engine sent, so it's translated; Load Skill's is the engine's message; a
   workflow's or an agent's is its own. */

import { engineText, type EngineMessage } from '#lib/app/errors.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

export const toolLabel = (tool: { label: string; kind?: string; label_said?: EngineMessage }): string =>
	tool.kind === 'node' ? t.node(tool.label) : engineText(tool.label, tool.label_said, t.engine);
