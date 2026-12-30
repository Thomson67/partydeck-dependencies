# Horizon Connect for PartyDeck · Internet sessions 2

Horizon Connect 1.4.2 by Xyjio and contributors, distributed under GPL-3.0.
See LICENSE and NOTICE.md inside the package, [original credits](../../notices/FH2-CREDITS.md)
and [complete pd13 source](../HorizonConnect-PartyDeck-src.tar.gz).
PartyDeck's Internet changes are also GPL-3.0. The archive keeps the original v48
plugin, relay modules, credits and license byte-for-byte. The existing private
Split and LAN paths still use that plugin. No change to Azimuth or playitd.

The additional HorizonConnect-Online.dll uses Horizon Connect's own hosting
routine with a previously paired playit agent. An explicit host launch requests
Free Roam (InternetHost=1) or Road Trip (2). The plugin waits for both the
tunnel and the local relay before requesting the activity once in offline
free roam. It leaves the normal host menu available on failure. An unverified
playit account produces a specific error instead of additional tunnel attempts.

An Internet guest with a selected relay and InternetJoin=1 (Free Roam) or
2 (Road Trip) requests the selected activity once driving controls are ready.
Guests use the same destination and game transition as the Social tile.
No guest account or playit agent is required. InternetJoin=0 preserves manual
selection. These online options never apply to private LAN or Split sessions.

## Build and test

Keep this folder next to the pd13 source archive and v48 folder in a checkout
of this mirror. Use Python 3.12+ and Zig 0.14.1 on PATH, or set ZIG to the
absolute path of the Zig executable. Run `python3 build.py`. The build script
checks both inputs, applies the source changes to a temporary copy, runs
the native state tests and cross-compiles the plugin for Windows x86-64.
The complete source changes are in build.py, internet.c and internet.h.
Verify the distributed artifacts with `sha256sum -c SHA256SUMS` from this folder.
The build does not use a playit account or start the game. Compiler output can
vary by platform.
