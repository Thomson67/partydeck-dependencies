# FH2 on PartyDeck · 2026-12-27

See [FH2 v48](v48/README.md) for the updated relay, AI navigation, Vulkan layer, Windows plug-ins, source files and checksums. Previous pinned builds remain available below.

Horizon Connect 1.4.2 by Xyjio and contributors (GPL-3.0). See NOTICE.md, LICENSE
and docs/ in the source archive for the full credits and third-party notices.
The original ZIP is unmodified. Use HorizonConnect-PartyDeck.dll in place of
the original plugin in a private Azimuth 1.0.4 installation. PartyDeck changes
the plugin to use Extra Options' actual FH2 address under Proton, adapts the
nearby allocation for low addresses and routes the Social tiles to the
PartyDeck relay when configured. The normal server list remains available.

The pd2 build originally added a one-shot join for guests in private Split and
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
Timeouts never count as replies. In pd4 both roles used a one-shot pause
and menu transition with manual confirmation.

Only the multiplayer private host installs the pd4 server/roadtrip.py.
It keeps the normal vote window if a seat is still joining and leaves
everyone on the drive until all connected drivers arrive. When a driver
pauses, resume driving or leave the session to release the others.
An incomplete Ready handshake at the end of preparation goes back to a
vote. The relay never sends a Ready message on a player's behalf.

The pd5 build keeps the guest listener running while AutoJoin=1. It consumes
each new synced host activity once. A missing or ambiguous reply never
rearms the last activity. Start waits for active driving controls and
released buttons. There is one retry if Pause has not opened. A private
join with AutoConfirm=1 gets at most one X press. Each player's local
fh2srv.py marks the active game session in its response to a session write.
The plugin checks that the request belongs to the pending private join
and waits for driving input. Manual confirmation, opening Pause and the
start of the connection cancel the pending action. If the prompt remains,
press X. This relies on session state and does not read the banner text.
There is no automation of votes, car selection or race readiness.

For the optional FH2-DualSense test20 controller mod, DualSense20=1 is
set only after PartyDeck checks the local file hash. The plugin validates
the loaded provider and its IGamepad methods, then forwards its controller
reading with the same short Menu/X presses as on XInput. No controller
mod code, assets or binaries are included. Unknown providers stay untouched.
The existing user controller files and the game's files are never edited.
Set HostMode=0 for manual hosting or AutoJoin=0 for a manual guest.
Online mode does not enable these controls.

The pd6 build allows the host one later Start retry if the first two
attempts came before the game accepted Pause. The guest timing is unchanged.
When using the supplied traffic.py the private relay retries handover of
civilian cars whose owner left before another holder finished loading.
After five seconds with no eligible holder it sends RemoveTraffic for
those copies. The traffic summary counts unowned, reassigned and retired
cars. This does not change player or race vehicles. PartyDeck installs this
file only on the split-screen host. NoTraffic=1 in [PartyDeck] on that host
selects Horizon Connect's --no-traffic option for the entire session.

The pd7 profile defaults to no traffic on new Split setups. RoadTraffic=1
is a separate experiment for the private Split relay. Extra Options reports
whether the driver has control. A worker sends one driving bit five times
per second to 192.168.247.11:5101. The host matches each private source IP
to its connected player. Missing callbacks, loading, menus, loss of focus
or an event suspend that driver's civilian traffic. The normal removal
and ownership messages still run. Traffic resumes after two seconds of
driving controls outside an event. No button or car data is in the signal.
This tests control availability rather than identifying a particular menu.
The tests simulate the relay and callbacks, not in-game loading times.

Split guests with AutoJoin enabled also track the host's connection number.
Two matching replies about a new P1 connection allow following the same
activity again. A timeout or a guest leaving alone does not reset AutoJoin.
P1 can reopen Free Roam through Social after an inactivity disconnect.
LAN continues to use the original activity query.

In pd8 the Split host waits for driving controls in offline Free Roam.
If neither XInput nor the Sony provider read the Start press, the worker
looks for a single Wine Windows.Gaming.Input gamepad in that instance.
It forwards that pad's readings, adding the short button press only when
no other buttons are held. A maximum of five attempts leaves enough time
for Pause to become available. LAN and guest timing are unchanged.

With Split and HostMode=3 the relay assigns a number to each explicit
CloseConnection from an unfinished P1 during a race. PDR2? reports it
only to the private P1 address while P1 is absent from both lobbies.
Two matching replies allow the activity prompt once back on the road.
Back consumes this offer. The relay cannot distinguish an inactivity
disconnect from a voluntary exit during a race. Rejoining clears the
offer and the normal guest auto-join mechanism follows the new session.
The game's timer, normal race completion and manual hosting are unchanged.

In pd9, private hosts can opt into experimental server drivers. The
private relay uses the existing fh2srv reader for DefaultCache.bin. It
ranks available offline UserInfo fields and skill within that cache.
It filters base stock vehicles from the host's read-only game database
by class, PI and shared buckets with the reference car. The online event
does not specify the solo car shortlist. No game data ships here.

In pd9 the first human finish supplies a sampled racing line, vehicle poses
and scoring landmarks for a rematch. The relay keeps up to six lines in
memory per activity. Course, race rules and Road Trip event must match.
Position, pace, avoidance and timing are calculated on the server. The
native solo AI, tuning, collision physics and result parity remain outside
this prototype. Only human finishes start the end timer. The relay keeps
the last synthetic peer internal and maps it to the unused remote slot
of each console, so the grid can contain twelve cars with indexes 1–11
on the wire. AI slots are reclaimed on reset. Tag events,
unknown data and missing profiles fall back to human races. Leave this
off for normal play. Tests use synthetic profiles, a temporary database
and the real relay message formats. Live Azimuth testing is still needed.

In pd10 the relay reads Tracks.Route and MediaName from the local database
and tries OpenWorld/<world>/AITracks/Route<route>.owt before the first grid.
It follows main links, applies the racing offset within the road width and
plans speed for bends, braking and laps. When available, TrackLocators in
Route<route>.nt align the circuit seam and initial grid positions.
The server uses heading samples from car
packets in the current session for opaque pose fields. It calculates position,
velocity, lap times and finish times on the relay. The pose approximation and
score messages still need in-game validation. Unsupported lines fall back to
the pd9 method. The relay never writes the game's files. Tests use synthetic
sprints, forks and circuits. Format reference from the FH2 Modding Guide:
https://fh2mods.com/developers/docs/guide/10-file-formats

In pd11 one human can race while others keep driving in Free Roam.
Every connected console keeps a session slot. With two connected humans
the relay can add ten rivals whether one or both enter. With only one
connected human it can add eleven. Only race entrants receive rival
objects, movement and scores.

In pd12 the private host can specify a grid mode after the difficulty in
`partydeck-rivals.txt`, for example `expert last`. The default `random`
shuffles all entrants once per race. In `last` mode all humans start
behind the AI, with the host at the back when racing. The relay assigns
the matching route markers to the AI after loading. Both consoles share
the same physical order. Human-only grids keep their original order.
AI movement and scoring wait 4.5 seconds after the relay enters the racing
state, 1.5 seconds longer than in pd11. The fallback recording uses the
same clock. This is an estimate that needs a visual check against GO.

In pd13 a two-team race uses the merged GameOptions NumTeams field
(428). The relay assigns PlayerChoices.TeamId (90) before car selection
and again on the final grid. P1 and P2 race together when there is an
opponent. With ten AI cars this gives them four AI teammates against six
opponents. Other human entrants and then AI fill the smaller team first.
At equal headcounts the next fastest AI joins the side with less combined
AI pace. Two humans alone race one on one. Individual starts clear stale
assignments. King and Infection retain their existing rules.
Protocol references in FH2MP include gameopts.NumTeams, game/consts.go
and game/objects.go (SetPlayerTeam).

Lobby fields, velocity, spin and scoring reference FH2MP (Charelene and contributors,
GPL-3.0, https://github.com/Charelene/FH2MP, native/internal/gameopts,
native/internal/playersetup and native/internal/game).

The source archive already includes the changes. Build it on Linux with
Zig 0.14.1 using `sh tools/build.sh`, or apply horizon-connect-proton.patch
to pristine Xyjio/horizon-connect v1.4.2 and use the same command. The publisher
uses the equivalent build.py command. No game files or Azimuth are included.

Forza XB1 Extra Options by RokkuDayo and contributors (GPL-3.0) is distributed
separately. The Azimuth_v1.0.4 tag predates loose file indexing. The mirror
includes the source snapshot from the release date with this feature.
