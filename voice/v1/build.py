"""Reproduce the optional Linux runtime from pinned Debian packages and the bridge."""
from pathlib import Path
import argparse, hashlib, io, json, subprocess, tarfile, tempfile, urllib.request, zipfile

HERE = Path(__file__).resolve().parent
PROJECTS = {'libopus0': 'o/opus', 'libprotobuf32t64': 'p/protobuf', 'gcc-17-base': 'g/gcc-17',
            'libstdc++6': 'g/gcc-17', 'libgamenetworkingsockets-dev': 'g/gamenetworkingsockets',
            'libgamenetworkingsockets1debian1': 'g/gamenetworkingsockets'}
LIBS = ('libopus.so.0', 'libprotobuf.so.32', 'libstdc++.so.6', 'libGameNetworkingSockets.so.1')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_zip(path, files):
    with zipfile.ZipFile(path, 'w') as archive:
        for name, data in sorted(files.items()):
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)

def build(work, cache, zig):
    files = {'README.md': (HERE/'README.md').read_bytes(), 'bridge.cpp': (HERE/'bridge.cpp').read_bytes()}
    (work/'steam').mkdir()
    for filename, digest in json.loads((HERE/'packages.json').read_text()).items():
        package = filename.split('_')[0]
        path = cache/filename
        if not path.exists():
            url = 'https://deb.debian.org/debian/pool/main/'+PROJECTS[package]+'/'+filename
            with urllib.request.urlopen(url,timeout=90) as r:
                path.write_bytes(r.read())
        data = path.read_bytes()
        if sha(data) != digest:
            raise ValueError(filename)
        with tarfile.open(fileobj=io.BytesIO(data[data.index(b'data.tar.')+60:])) as tar:
            for m in tar:
                if not m.isfile():
                    continue
                name = Path(m.name).name
                if '/include/GameNetworkingSockets/steam/' in m.name and name.endswith('.h'):
                    (work/'steam'/name).write_bytes(tar.extractfile(m).read())
                if name == 'copyright' and '/doc/' in m.name:
                    files['licenses/'+package+'.txt'] = tar.extractfile(m).read()
                if '/lib/x86_64-linux-gnu/' in m.name and not name.endswith('.py'):
                    for lib in LIBS:
                        if name == lib or name.startswith(lib+'.'):
                            files[lib] = tar.extractfile(m).read()
    assert all(lib in files for lib in LIBS)
    assert all('licenses/'+k+'.txt' in files for k in PROJECTS if k!='libstdc++6')
    (work/LIBS[-1]).write_bytes(files[LIBS[-1]])
    subprocess.run([zig,'cc','-std=c++17','-fno-exceptions','-fno-rtti','-O2','-fvisibility=hidden',
                    '-shared','-fno-sanitize=all','-nostdlib++','-s',str(HERE/'bridge.cpp'),
                    '-I.','-target','x86_64-linux-gnu.2.38','-fPIC',LIBS[-1],'-o','voice.so'],
                   cwd=work,check=True)
    files['voice.so'] = (work/'voice.so').read_bytes()
    target = HERE/'PartyDeck-Voice-v1-linux-x86_64.zip'
    write_zip(target, files)
    manifest = {n:[len(b),sha(b)] for n,b in files.items() if not n.startswith('licenses/')}
    manifest[target.name] = [target.stat().st_size,sha(target.read_bytes())]
    (HERE/'manifest.json').write_bytes((json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode())

if __name__ == '__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--zig',default='zig')
    args.add_argument('--cache',type=Path)
    opt=args.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        build(Path(tmp),opt.cache or Path(tmp),opt.zig)
