"""Build the test plugin without modifying or publishing any releases."""
import hashlib
from pathlib import Path
import subprocess
from build import build_proton
import sys

subprocess.run([sys.executable, str(Path(__file__).with_name("v48") / "verify.py")], check=True)

source = Path('upstream')
out = Path('out')
out.mkdir()
subprocess.run(['git', 'clone', '--depth=1', '-b', 'v1.4.2',
                'https://github.com/Xyjio/horizon-connect.git', source], check=True)
if subprocess.check_output(['git', '-C', source, 'rev-parse', 'HEAD']).strip() != b'fbc846d559db4caaf4ba3e065d073ae691f33893':
    raise ValueError('Horizon Connect tag changed')
build_proton(source, out)
subprocess.run(["python3", str(Path(__file__).with_name("test_guest.py"))], check=True)
dll = out/'HorizonConnect-PartyDeck.dll'
print(dll.name, dll.stat().st_size, hashlib.sha256(dll.read_bytes()).hexdigest())

# Prepare the branch's two immutable upstream packages and GPL sources.
from urllib.request import urlopen
import tarfile
import json

def archive_tree(tree, filename):
    with tarfile.open(out/filename, 'w:gz') as archive:
        archive.add(tree, arcname='source', filter=lambda m: None if '.git' in Path(m.name).parts else m)

archive_tree(source, 'HorizonConnect-PartyDeck-src.tar.gz')
extra = Path('extra')
subprocess.run(['git', 'init', '-q', extra], check=True)
subprocess.run(['git', '-C', extra, 'fetch', '--depth=1', 'https://github.com/RokkuDayo/ForzaHorizon2_ExtraOptions.git',
                'd6d2003826d32455a8a4e64c30f474feda4dabaf'], check=True)
subprocess.run(['git', '-C', extra, 'checkout', '--detach', 'FETCH_HEAD'], check=True)
archive_tree(extra, 'ExtraOptions-src.tar.gz')
for row in json.loads(Path('fh2/upstream.json').read_text()):
    with urlopen(row['url'], timeout=90) as r:
        content = r.read(row['size'] + 1)
    if len(content) != row['size'] or hashlib.sha256(content).hexdigest() != row['sha256']:
        raise ValueError(row['name'])
    (out/row['name']).write_bytes(content)
for path in out.iterdir():
    print(path.name, path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest())
