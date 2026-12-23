/* The browser suite (e2e/CLAUDE.md): a scratch engine on 8731 and the editor's dev server on 5199,
   never the developer's engine on 8730. Both start here and stop when the run ends. */

import { chromium, defineConfig, devices } from '@playwright/test';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { scratchEnv, TEST_DEFAULTS } from './scripts/scratch-env.mjs';
import { PHONE } from './e2e/phone-size.ts';

const ENGINE = 'http://127.0.0.1:8731';
const EDITOR = 'http://localhost:5199';

/** Playwright's Chrome Headless Shell, beside its Chromium: the build JIG installs, where a full
    Chrome won't start in Claude Code's sandbox. */
function headlessShell(): string {
	const full = chromium.executablePath();
	return full.replace(/chromium-(\d+)\/chrome-linux64\/chrome$/, 'chromium_headless_shell-$1/chrome-headless-shell-linux64/chrome-headless-shell');
}

// The specs of a phone's window, which run only in the phone project.
export const PHONE_SPECS = /phone[^/]*\.spec\.ts$/;

// The shipped defaults' specs, which run on an engine of their own (playwright.shipped.config.ts).
const SHIPPED_SPECS = /[\\/]shipped[\\/]/;

// A microphone that beeps, allowed without asking, for dictation (chat-dictation.spec.ts).
const FAKE_MICROPHONE = ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'];

// One scratch home for the run. The config is read again in each worker; they inherit this.
process.env.JIG_E2E_HOME ??= mkdtempSync(join(tmpdir(), 'jig-e2e-'));
const home = process.env.JIG_E2E_HOME;

export default defineConfig({
	testDir: 'e2e',
	// One engine holds the state, so tests run one at a time; each starts from a fresh install.
	workers: 1,
	fullyParallel: false,
	forbidOnly: !!process.env.CI,
	reporter: 'list',
	globalSetup: './e2e/global-setup.ts',
	globalTeardown: './e2e/global-teardown.ts',
	use: {
		baseURL: EDITOR,
		// Signed in with the session setup made (e2e/global-setup.ts).
		storageState: join(home, 'browser.json'),
		viewport: { width: 1400, height: 850 },
		trace: 'retain-on-failure'
	},
	// The desktop's, then a phone's for the phone specs alone (e2e/CLAUDE.md): each spec runs once.
	projects: [
		{
			name: 'chromium',
			testIgnore: [PHONE_SPECS, SHIPPED_SPECS],
			use: {
				...devices['Desktop Chrome'],
				viewport: { width: 1400, height: 850 },
				launchOptions: { args: FAKE_MICROPHONE }
			}
		},
		{
			name: 'phone',
			testMatch: PHONE_SPECS,
			testIgnore: SHIPPED_SPECS,
			use: {
				// Android's Chrome, touch and a mobile page, held upright at the specs' size.
				...devices['Pixel 7'],
				viewport: PHONE,
				launchOptions: { args: FAKE_MICROPHONE }
			}
		}
	],
	webServer: [
		{
			command: 'uv run --project engine jig --port 8731',
			url: `${ENGINE}/api/health`,
			// A home of its own, no real Ollama server, and the suite's own defaults
			// (scripts/scratch-env.mjs); Render Layout's Chromium Playwright's own, opening the
			// print page on Vite (render-layout.spec.ts).
			env: { ...scratchEnv(home), JIG_DEFAULTS_DIR: TEST_DEFAULTS, JIG_CHROMIUM: headlessShell(), JIG_DEV_EDITOR: EDITOR },
			reuseExistingServer: false,
			timeout: 120_000
		},
		{
			command: 'npx vite dev --port 5199 --strictPort',
			url: EDITOR,
			env: { JIG_ENGINE_URL: ENGINE, JIG_E2E_HOME: home },
			reuseExistingServer: false,
			timeout: 120_000
		}
	]
});
