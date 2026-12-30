"""Build the separate Horizon Connect 1.4.2 Internet variant, retaining v48 for Split and LAN."""
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
SOURCE = BASE/'HorizonConnect-PartyDeck-src.tar.gz'
V48 = BASE/'v48/HorizonConnect-PartyDeck.zip'


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Horizon Connect source mismatch at {old!r}')
    return text.replace(old, new)


def adapt(folder):
    plugin = folder/'plugin'
    for name in ('internet.h', 'internet.c'):
        shutil.copyfile(HERE/name, plugin/name)
    path = plugin/'input.c'
    s = path.read_text('utf-8')
    s = replace(s, 'static int pd_role;', '''#include "internet.h"
static int pd_role, pd_internet, pd_guest;
static wchar_t pd_destination[128];
static volatile LONG pd_verify_account;''')
    s = replace(s, '  if (!rel[0] && !pd_role) return;', '''  wchar_t agent[64];
  GetPrivateProfileStringW(L"online", L"SecretName", L"", agent, 64, g_ini);
  pd_internet = pd_online_request(GetPrivateProfileIntW(L"PartyDeck", L"InternetHost", 0, g_ini),
      !target[0], GetPrivateProfileIntW(L"online", L"OpenToLan", 0, g_ini),
      GetPrivateProfileIntW(L"PartyDeck", L"Split", 0, g_ini),
      !wcscmp(agent, L"partydeck-playit.txt"), rel[0] != 0);
  pd_guest = pd_online_join(GetPrivateProfileIntW(L"PartyDeck", L"InternetJoin", 0, g_ini),
      target[0] && wcscmp(target, pd_relay) && !pd_role,
      GetPrivateProfileIntW(L"PartyDeck", L"InternetHost", 0, g_ini),
      GetPrivateProfileIntW(L"online", L"OpenToLan", 0, g_ini),
      GetPrivateProfileIntW(L"PartyDeck", L"Split", 0, g_ini), rel[0] != 0);
  if (pd_guest) {
    wcscpy(pd_destination, target);
    pd_internet = pd_guest;
  }
  if (pd_internet) pd_role = pd_internet;
  if (!rel[0] && !pd_role) return;''')
    path.write_text(s, encoding='utf-8', newline='\n')

    path = plugin/'online.c'
    s = path.read_text('utf-8')
    s = replace(s, '    logf("playit: create tunnel, try %d -> %.400s", i + 1, reply ? reply : "(no answer)");',
                '''    if (reply && strstr(reply, "RequiresVerifiedAccount")) {
      logf("PartyDeck: playit RequiresVerifiedAccount");
      InterlockedExchange(&pd_verify_account, 1);
      WritePrivateProfileStringW(L"PartyDeck", L"HostError", L"RequiresVerifiedAccount", g_ini);
      free(reply);
      return 0;
    }''')
    s = replace(s, '  g_hostState = 1;\n  char secret[256];', '''  g_hostState = 1;
  InterlockedExchange(&pd_verify_account, 0);
  char secret[256];''')
    s = replace(s, '    if (!load_secret(secret, sizeof secret) && !playit_claim(secret, sizeof secret, "self-managed"))',
                '''    if (!load_secret(secret, sizeof secret) &&
        ((pd_internet && !pd_consumed) || !playit_claim(secret, sizeof secret, "self-managed")))''')
    s = replace(s, '    if (self_managed || attempt) break;',
                '    if (pd_verify_account || pd_internet || self_managed || attempt) break;')
    s = replace(s, '      g_hostState = 3;', '''      WritePrivateProfileStringW(L"PartyDeck", L"HostError", NULL, g_ini);
      g_hostState = 3;''')
    path.write_text(s, encoding='utf-8', newline='\n')

    path = plugin/'menu.c'
    s = path.read_text('utf-8')
    s = replace(s, 'static const wchar_t *host_state_text(void) {', '''static const wchar_t *host_state_text(void) {
  if (pd_verify_account && g_hostState < 0)
    return GetPrivateProfileIntW(L"PartyDeck", L"French", 0, g_ini)
        ? L"Vérifiez votre compte playit.gg" : L"Verify your playit.gg account";''')
    s = replace(s, 'static DWORD WINAPI pd_watch_host(void *unused) {',
                '''#include "internet.c"
static DWORD WINAPI pd_watch_host(void *unused) {
  if (pd_internet) return pd_start_internet();''')
    s = replace(s, '  int split_host = pd_split && pd_role > 0;',
                '  int split_host = (pd_split || pd_internet) && pd_role > 0;')
    s = replace(s, '  if (split_host && current == 1) { since = 0; return; }',
                '''  if (pd_internet && current < 3 && !pd_online_pause(g_hostState, current, pd_consumed, pd_guest)) {
    since = 0; return;
  }
  if (split_host && current == 1) { since = 0; return; }''')
    s = replace(s, '  if (pd_race_exit && g_lastMode != 2) return;', '''  if (pd_internet && g_lastMode < 3 &&
      !pd_online_pause(g_hostState, g_lastMode, pd_consumed, pd_guest)) return;
  if (pd_race_exit && g_lastMode != 2) return;''')
    s = replace(s, '  if (!online_set_join(pd_relay)) { logf("PartyDeck: autojoin unavailable"); return; }',
                '''  if (pd_internet) {
    const wchar_t *address = pd_guest ? pd_destination : NULL;
    if ((!pd_guest && g_hostState != 3) || g_joinRequested || !online_set_join(address)) {
      logf("PartyDeck: automatic Internet session unavailable, use Social");
      return;
    }
    garage_send(address);
    g_joinRoadTrip = mode == 2;
    g_next = PAGE_JOIN;
    g_nextAt = GetTickCount64();
    if (pd_guest) logf("PartyDeck: automatic Internet join (%d)", mode);
    else logf("PartyDeck: automatic Internet host (%d)", mode);
    return;
  }
  if (!online_set_join(pd_relay)) { logf("PartyDeck: autojoin unavailable"); return; }''')
    path.write_text(s, encoding='utf-8', newline='\n')


def build():
    if sha256(SOURCE.read_bytes()).hexdigest() != '6e3cc18d4f5e23b9713d846ed364c671cc0eaa4b9d2049b1f8f2e2c92c0623c0':
        raise ValueError('pd13 source')
    if sha256(V48.read_bytes()).hexdigest() != '58a86eaa5726678ede3010876b55fef7fea624477cbe3cb965afb19c9320756c':
        raise ValueError('v48 archive')
    zig = os.environ.get('ZIG', 'zig')
    if subprocess.check_output([zig, 'version']).strip() != b'0.14.1':
        raise ValueError('Zig 0.14.1 required')
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(SOURCE) as src:
            src.extractall(tmp, filter='data')
        work = Path(tmp)/'source'
        adapt(work)
        check = work / ('check.exe' if os.name == 'nt' else 'check')
        subprocess.run([zig, 'cc', '-O2', str(HERE/'check.c'), '-o', str(check)], cwd=work, check=True)
        subprocess.run([str(check)], cwd=work, check=True)
        dll = work/'HorizonConnect-Online.dll'
        subprocess.run([zig, 'cc', '-target', 'x86_64-windows-gnu', '-O2', '-s', '-shared',
                        'plugin/horizonconnect.c', '-lws2_32', '-lwinhttp', '-lole32',
                        '-luser32', '-lshell32', '-ladvapi32', '-lgdi32', '-o', dll.name],
                       cwd=work, check=True)
        binary = dll.read_bytes()
        for marker in (b'FH2PluginInitialize\0', b'FH2PluginVehicleUpdate\0', b'automatic Internet host',
                       b'RequiresVerifiedAccount', 'InternetHost'.encode('utf-16le'),
                       b'automatic Internet join', 'InternetJoin'.encode('utf-16le')):
            if marker not in binary:
                raise ValueError(marker)
        candidate = HERE/V48.name
        with ZipFile(V48) as original, ZipFile(candidate, 'w') as archive:
            for name in original.namelist():
                archive.writestr(ZipInfo(name), original.read(name), compress_type=ZIP_DEFLATED)
            archive.writestr(ZipInfo(dll.name), binary, compress_type=ZIP_DEFLATED)
            archive.writestr(ZipInfo('ONLINE.md'), (HERE/'README.md').read_bytes(), compress_type=ZIP_DEFLATED)
        with ZipFile(V48) as original, ZipFile(candidate) as archive:
            for name in original.namelist():
                assert original.read(name) == archive.read(name)
        print(candidate.name, candidate.stat().st_size, sha256(candidate.read_bytes()).hexdigest())
        print(dll.name, len(binary), sha256(binary).hexdigest())


if __name__ == '__main__':
    build()
