/* The browser suite's run on the defaults JIG ships (e2e/CLAUDE.md), not the suite's own: what a
   new install opens on, so the two can't drift apart unseen. A scratch engine on 8732 seeding
   `engine/jig/defaults/` and the editor's dev server on 5198, started here and stopped when the run
   ends, as the suite's are; its specs are `e2e/shipped/`, which the suite's own run leaves out. */

import { defineConfig, devices } from '@playwright/test';
import { scratchEnv } from './scripts/scratch-env.mjs';
import { PHONE } from './e2e/phone-size.ts';
import suite, { PHONE_SPECS } from './playwright.config.ts';

const ENGINE = 'http://127.0.0.1:8732';
const EDITOR = 'http://localhost:5198';

// Read by e2e/global-setup.ts, which the workers' processes inherit.
process.env.JIG_E2E_ENGINE = ENGINE;
process.env.JIG_E2E_EDITOR = EDITOR;
const home = process.env.JIG_E2E_HOME ?? '';

export default defineConfig({
	...suite,
	testDir: 'e2e/shipped',
	use: { ...suite.use, baseURL: EDITOR },
	projects: [
		{ name: 'chromium', testIgnore: PHONE_SPECS, use: { ...devices['Desktop Chrome'], viewport: { width: 1400, height: 850 } } },
		{ name: 'phone', testMatch: PHONE_SPECS, use: { ...devices['Pixel 7'], viewport: PHONE } }
	],
	webServer: [
		{
			// No JIG_DEFAULTS_DIR: the engine seeds the defaults it ships.
			command: 'uv run --project engine jig --port 8732',
			url: `${ENGINE}/api/health`,
			env: { ...scratchEnv(home), JIG_DEV_EDITOR: EDITOR },
			reuseExistingServer: false,
			timeout: 120_000
		},
		{
			command: 'npx vite dev --port 5198 --strictPort',
			url: EDITOR,
			env: { JIG_ENGINE_URL: ENGINE, JIG_E2E_HOME: home },
			reuseExistingServer: false,
			timeout: 120_000
		}
	]
});
