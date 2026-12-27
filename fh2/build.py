"""Rebuild the PartyDeck variant from the pinned upstream tree, without running it."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED


def package_plugin(source, out):
    with ZipFile(out/'HorizonConnect-PartyDeck.zip', 'w', compression=ZIP_DEFLATED) as z:
        z.write(out/'HorizonConnect-PartyDeck.dll', 'HorizonConnect-PartyDeck.dll')
        z.write(source/'server/relay.py', 'relay.py')
        z.write(source/'server/pd_rivals.py', 'pd_rivals.py')
        z.write(source/'server/pd_routes.py', 'pd_routes.py')
        z.write(source/'server/roadtrip.py', 'roadtrip.py')
        z.write(source/'server/traffic.py', 'traffic.py')
        z.write(source/'server/fh2srv.py', 'fh2srv.py')
        for notice in ('LICENSE', 'NOTICE.md'):
            z.write(source/notice, notice)


def build_proton(source, out):
    patch = Path(__file__).with_name('horizon-connect-proton.patch').resolve()
    env = {k: os.environ[k] for k in ('HOME', 'PATH', 'LANG') if k in os.environ}
    subprocess.run(['git', 'apply', '--check', str(patch)], check=True, cwd=source, env=env)
    subprocess.run(['git', 'apply', str(patch)], check=True, cwd=source, env=env)
    with tempfile.TemporaryDirectory() as work:
        zig = os.environ.get('ZIG')
        if not zig:
            subprocess.run([sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check',
                            '--target', work, '--no-deps', '--only-binary=:all:', 'ziglang==0.14.1'],
                           check=True, cwd=work, env=env)
            zig = str(Path(work)/'ziglang/zig')
        if subprocess.check_output([zig, 'version'], env=env).strip() != b'0.14.1':
            raise ValueError('Expected Zig 0.14.1')
        dll = out.resolve() / 'HorizonConnect-PartyDeck.dll'
        subprocess.run([zig, 'cc', '-target', 'x86_64-windows-gnu',
                        '-shared', '-O2', '-o', str(dll),
                        'plugin/horizonconnect.c', '-lws2_32', '-lwinhttp', '-lole32',
                        '-luser32', '-lshell32', '-ladvapi32', '-lgdi32'],
                       check=True, cwd=source, env=env)
        data = dll.read_bytes()
        pe = struct.unpack_from('<I', data, 60)[0]
        if (data[pe:pe+6] != b'PE\x00\x00\x64\x86' or b'FH2PluginInitialize\0' not in data
                or b'PartyDeck: Social' not in data or b'FH2PluginVehicleUpdate\0' not in data
                or b'PartyDeck: autojoin' not in data or b'PartyDeck: auto host' not in data
                or b'PartyDeck: host choice' not in data or b'PartyDeck: confirm private session' not in data
                or b'PartyDeck: host race exit' not in data or b'PartyDeck: Wine Gamepad fallback' not in data
                or b'PartyDeck: DualSense input' not in data):
            raise ValueError('Invalid Horizon Connect plugin')
    package_plugin(source, out)
    for item in (patch, Path(__file__)):
        (source/item.name).write_bytes(item.read_bytes())
    (source/'PARTYDECK.md').write_bytes(Path(__file__).with_name('README.md').read_bytes())
