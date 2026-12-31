# PartyDeck Voice 1 • Linux x86-64

Optional native files for PartyDeck Voice. PartyDeck loads these files in a separate process, only for players who opt in. Requires glibc 2.38+, libcrypto.so.3, libgcc_s, zlib and SDL2 on the target system.

- Valve and contributors, [GameNetworkingSockets 1.6.1](https://github.com/ValveSoftware/GameNetworkingSockets), BSD-3-Clause.
- Xiph.Org Foundation and contributors, [Opus 1.5.2](https://opus-codec.org/), BSD-style license. See the included Debian copyright file for additional notices.
- Google and contributors, [Protocol Buffers 3.21.12](https://github.com/protocolbuffers/protobuf), BSD-3-Clause and bundled notices.
- Free Software Foundation and contributors, [GCC 17 libstdc++](https://gcc.gnu.org/), GPL with the GCC Runtime Library Exception. See the package notices for individual components.
- PartyDeck Voice bridge, source in `bridge.cpp`. No Steamworks, games, user settings or session invitations are included.

The [test release](https://github.com/Thomson67/partydeck-dependencies/releases/tag/PartyDeck-Voice-v1) includes the runtime and a separate source kit containing the Debian sources, patches, licenses and bridge. `sources.json` records upstream URLs, SHA-256 and sizes. `packages.json` pins the inputs. The runtime archive also contains all notices.

To rebuild, run `python3 build.py --zig /path/to/zig` with Zig 0.14.1 and Python 3.11+. The build reads the pinned Debian packages over HTTPS or from the supplied cache. Only the small PartyDeck bridge is compiled locally.
