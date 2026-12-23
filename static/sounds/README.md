# Sounds

The window's sounds (docs/editors/window/tray.md#sounds): the twelve packs of [uisfx.com](https://uisfx.com)'s library, 78 sounds each, copied as they are from the MP3s in the npm package `uisfx`, version 0.4.0 (published 14 July 2026, its tarball's SHA-1 `6ca836e549bc762c544249bda9290f38dfee8c42`), on 28 November 2026. Nothing else of the package is taken: its code isn't run and it isn't a dependency.

The sounds are dedicated to the public domain under CC0 1.0 (`LICENSE-AUDIO`, the package's own); JIG credits uisfx.com in About and the docs, though CC0 doesn't ask it. To take a newer version, copy its `sounds/<pack>/*.mp3` over these and change the version here; `src/lib/app/sounds/library.ts` names the packs and sounds, and its test checks every file is here.
