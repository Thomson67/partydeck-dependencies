# Horizon Connect for PartyDeck · Protected Online host

Horizon Connect 1.4.2 by Xyjio and contributors, distributed under GPL-3.0.
The archive includes LICENSE and NOTICE.md. See the [credits](../../notices/FH2-CREDITS.md),
[full pd13 source](../HorizonConnect-PartyDeck-src.tar.gz) and [Online 2 changes](../online2).
The host change in build.py is also GPL-3.0.

Run `python3 -B build.py` with Zig 0.14.1 from this checkout. The build reuses
the Online 2 source preparation and tests. The original plugins, relay, credits
and license are preserved byte for byte. Only password-protected hosts use
HorizonConnect-Protected.dll. On these launches the playit tunnel always
targets PartyDeck on UDP 5101, while FH2 uses its own per-launch loopback port.
The PartyDeck launcher handles admission. This DLL alone does not implement passwords.
A custom playit origin must point to 127.0.0.1 port 5101.
