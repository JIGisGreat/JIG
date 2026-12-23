/* Each pass of a run with --repeat starts from a fresh install (run.mjs): Delete Everything, as
   Preferences does it and the browser suite before each test (e2e/fixtures.ts), then what run.mjs
   sets up before the first pass again: JIG's runtime and the model lent (lend.mjs) and the agent.
   The account stays, and so do the runtime and models folders, the lent links among them. */

import { totp } from '../scratch-env.mjs';
import { CATEGORIES, SKILLS } from './jobs.mjs';

/** The agent every job's chat is with: the model, every node in `CATEGORIES` as tools set to
    Never Ask, and `SKILLS`. */
export function makeAgent(call, { model, context, thinking }) {
	const tools = CATEGORIES.map((ref) => ({ kind: 'category', ref, approval: 'never' }));
	return call('POST', '/api/agents', {
		name: 'Tool Check',
		values: { agent_model: model, agent_tools: tools, agent_skills: SKILLS, agent_context: context, agent_thinking: thinking },
		tool_approval: 'never'
	});
}

/** Delete Everything on the scratch engine at `engine`, whose account `signUp` gave: the
    variables and the files folder too. Only a session may (never a token), confirmed by the
    authenticator's code (engine/jig/api/start_over.py). */
export async function startOver(engine, account) {
	const res = await fetch(`${engine}/api/delete-everything`, {
		method: 'POST',
		headers: { 'content-type': 'application/json', cookie: `${account.cookie.name}=${account.cookie.value}`, 'x-jig-session': account.sessionKey },
		body: JSON.stringify({ code: totp(Buffer.from(account.seed)), variables: true, files: true })
	});
	if (!res.ok) throw new Error(`Delete Everything: ${res.status} ${await res.text()}`);
}
