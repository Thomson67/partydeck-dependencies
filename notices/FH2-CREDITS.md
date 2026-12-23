# FH2 on PartyDeck · 2026-12-23

Horizon Connect 1.4.2 by Xyjio and contributors (GPL-3.0). See NOTICE.md, LICENSE
and docs/ in the source archive for the full credits and third-party notices.
The original ZIP is unmodified. Use HorizonConnect-PartyDeck.dll in place of
the original plugin in a private Azimuth 1.0.4 installation. PartyDeck changes
the plugin to use Extra Options' actual FH2 address under Proton, adapts the
nearby allocation for low addresses and routes the Social tiles to the
PartyDeck relay when configured. The normal server list remains available.

The source archive already includes the changes. Build it on Linux with
Zig 0.14.1 using `sh tools/build.sh`, or apply horizon-connect-proton.patch
to pristine Xyjio/horizon-connect v1.4.2 and use the same command. The publisher
uses the equivalent build.py command. No game files or Azimuth are included.

Forza XB1 Extra Options by RokkuDayo and contributors (GPL-3.0) is distributed
separately. The Azimuth_v1.0.4 tag predates loose file indexing. The mirror
includes the source snapshot from the release date with this feature.
