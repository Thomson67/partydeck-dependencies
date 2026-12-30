# PartyDeck · FH2 v48

These files support the [FH2 test branch](https://github.com/Thomson67/partydeck-batocera/tree/test/fh2). PartyDeck pins both archives by Git commit, size and SHA-256. Run `python3 verify.py` from this directory to check the release. The existing pd13 package and its pinned URLs remain available.

* `HorizonConnect-PartyDeck.zip` is the tested pd13 relay update. It includes the start, finish, standings and paint changes. The plugin in that archive is still the base pd13 DLL.
* `PartyDeck-FH2-v48.zip` supplies 79 PartyDeck driving profiles, 24 generated arena navigation grids, and the Linux x86-64 Vulkan layer and manifest. These are computed AI guidance tables. No game archive, Azimuth executable, player profile, game save, screenshot or diagnostic log is required in the distribution.
* `native/` mirrors the four Windows binaries embedded in the tested adapter. PartyDeck selects the right variant at runtime. Do not copy all of them into a game directory.

## MangoHud compatibility

The v48 Vulkan layer in `1.4.2-pd13-amd-v48/leger48/compat/` accepts an overlay's request for the next layer's `vkCreateDevice` with a null instance. Device creation still resolves the instance from the physical device. This keeps the AMD image lifetime fix active with the system MangoHud on Batocera 43apuv.1. The manifest and all 103 navigation files are unchanged.

The [previous v48 archive](https://github.com/Thomson67/partydeck-dependencies/blob/2abb09f62e41058df2824f1af7984e0d99a949b4/fh2/v48/PartyDeck-FH2-v48.zip) remains pinned for earlier launchers.

## Corresponding source and credits

Horizon Connect 1.4.2 is by Xyjio and contributors. See [the full notices](src/NOTICE.md), [GPL v3](src/LICENSE), [upstream credits](../../notices/FH2-CREDITS.md) and [the pd13 source tree](../HorizonConnect-PartyDeck-src.tar.gz). The archive includes the upstream licence files and build tools. The changes here are PartyDeck's December 2026 split-screen adaptations. The server files in `src/server/` replace the three corresponding pd13 files. The two complete variants of `plugin/menu.c` add the local solo readiness check (v23) and the split guest Start check (v25). Each is built separately.

For a source build, run these commands from this directory with Zig 0.14.1 and the Vulkan development headers. The Windows plug-ins use the Extra Options vehicle callback. The layer uses the Vulkan loader interface from Khronos. Compiler output can vary with paths and the toolchain. The launcher checks the exact release binaries.

```sh
mkdir -p build
tar -xzf ../HorizonConnect-PartyDeck-src.tar.gz -C build
cp src/server/*.py build/source/server/
for variant in v23 v25
do
  cp "src/menu-$variant.c" build/source/plugin/menu.c
  strip=
  if [ "$variant" = v25 ]; then strip=-s; fi
  zig cc -target x86_64-windows-gnu -shared -O2 $strip \
    build/source/plugin/horizonconnect.c -lws2_32 -lwinhttp -lole32 -luser32 -lshell32 -ladvapi32 -lgdi32 \
    -o "build/HorizonConnect-$variant.dll"
done
zig cc -target x86_64-linux-gnu.2.31 -O2 -s -shared -fPIC -fvisibility=hidden \
  -I"${VULKAN_HEADERS}/include" src/leger48/sonde47.c -lpthread -o build/sonde47.so
```

For the other two plug-ins use an x64 Native Tools command prompt with MSVC 14.50 and Windows SDK 10.0.26100.0, from this directory. The tested PDImpact17 binary is distributed as PDImpact.dll.

```bat
cl /nologo /c /TC /std:c11 /O2 /Oi /GS /Zl /W3 /WX /utf-8 /Foduel.obj src\balade\duel.c
link /nologo /dll /incremental:no /nodefaultlib /opt:ref /opt:icf /Brepro /entry:_DllMainCRTStartup /out:PDDuel.dll duel.obj kernel32.lib BufferOverflowU.lib libcmt.lib
cl /nologo /c /TC /std:c11 /O2 /Oi /GS /Zl /W3 /WX /utf-8 /Fomoteur17.obj src\moteur\moteur.c
link /nologo /dll /incremental:no /nodefaultlib /opt:ref /opt:icf /Brepro /entry:_DllMainCRTStartup /out:PDImpact17.dll moteur17.obj kernel32.lib BufferOverflowU.lib libcmt.lib
```

The layer retains the tested internal name `VK_LAYER_FH2_measure47`. Its manifest version is 48. PartyDeck enables it locally for the two-player split-screen launch. It needs no system-wide registration.
