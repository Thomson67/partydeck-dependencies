"""Build the test plugin without modifying or publishing any releases."""
import hashlib
from pathlib import Path
import subprocess
from build import build_proton

source = Path('upstream')
out = Path('out')
out.mkdir()
subprocess.run(['git', 'clone', '--depth=1', '-b', 'v1.4.2',
                'https://github.com/Xyjio/horizon-connect.git', source], check=True)
if subprocess.check_output(['git', '-C', source, 'rev-parse', 'HEAD']).strip() != b'fbc846d559db4caaf4ba3e065d073ae691f33893':
    raise ValueError('Horizon Connect tag changed')
build_proton(source, out)
dll = out/'HorizonConnect-PartyDeck.dll'
print(dll.name, dll.stat().st_size, hashlib.sha256(dll.read_bytes()).hexdigest())
