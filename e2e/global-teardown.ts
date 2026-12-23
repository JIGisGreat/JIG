/* Remove the scratch home the config made. */

import { rmSync } from 'node:fs';
import { basename } from 'node:path';

export default async function teardown(): Promise<void> {
	const home = process.env.JIG_E2E_HOME;
	if (home && basename(home).startsWith('jig-e2e-')) rmSync(home, { recursive: true, force: true });
}
