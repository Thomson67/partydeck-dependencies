# FH2 on PartyDeck · 2026-12-24

Horizon Connect 1.4.2 by Xyjio and contributors (GPL-3.0). See NOTICE.md, LICENSE
and docs/ in the source archive for the full credits and third-party notices.
The original ZIP is unmodified. Use HorizonConnect-PartyDeck.dll in place of
the original plugin in a private Azimuth 1.0.4 installation. PartyDeck changes
the plugin to use Extra Options' actual FH2 address under Proton, adapts the
nearby allocation for low addresses and routes the Social tiles to the
PartyDeck relay when configured. The normal server list remains available.

The pd2 build adds an optional one-shot join for guests in private Split and
LAN sessions. Only the private host uses the supplied server/relay.py. It
reports whether player 1 has synced into Free Roam or Road Trip on UDP 5101.
Guests wait for two consistent replies, then use the Extra Options vehicle
callback and Horizon Connect's controller support to tap Start once when
driving. Opening Pause manually works too. The game may ask for confirmation.
Guests with AutoJoin off and the Internet mode never send that tap.
The standalone Internet mode keeps the original server script.

The pd3 build also starts the private activity for player 1. HostMode=1
selects Free Roam, 2 selects Road Trip and 0 leaves creation manual. This
only runs with OpenToLan=1 and Relay=192.168.247.11:5101. Two replies from
the idle relay are required before the driver can start the activity.
The pd4 build adds HostMode=3, a one-shot two-tile prompt on player 1.
Select the activity with the controller to host it directly. Back cancels
and View still opens the ordinary browser. French=1 selects French labels.
Timeouts never count as replies. Both roles use the same one-shot pause
and menu transition. The plugin never presses a confirmation button.

Only the multiplayer private host installs the pd4 server/roadtrip.py.
It keeps the normal vote window if a seat is still joining and leaves
everyone on the drive until all connected drivers arrive. When a driver
pauses, resume driving or leave the session to release the others.
An incomplete Ready handshake at the end of preparation goes back to a
vote. The relay never sends a Ready message on a player's behalf.

The source archive already includes the changes. Build it on Linux with
Zig 0.14.1 using `sh tools/build.sh`, or apply horizon-connect-proton.patch
to pristine Xyjio/horizon-connect v1.4.2 and use the same command. The publisher
uses the equivalent build.py command. No game files or Azimuth are included.

Forza XB1 Extra Options by RokkuDayo and contributors (GPL-3.0) is distributed
separately. The Azimuth_v1.0.4 tag predates loose file indexing. The mirror
includes the source snapshot from the release date with this feature.
