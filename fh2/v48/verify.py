"""Check the exact FH2 v48 release files and the source of each packaged server change."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import json
import re
import tarfile

here = Path(__file__).resolve().parent
for row in (here / 'SHA256SUMS').read_text('utf-8').splitlines():
    digest, filename = row.split('  ', 1)
    assert sha256((here / filename).read_bytes()).hexdigest() == digest, filename

with ZipFile(here / 'PartyDeck-FH2-v48.zip') as archive:
    assert not archive.testzip()
    assert len(archive.namelist()) == len(set(archive.namelist())) == 105
    assert Counter(Path(f).suffix for f in archive.namelist()) == {'.nav':24, '.pdr':79, '.so':1, '.json':1}
    layer = '1.4.2-pd13-amd-v48/leger48/compat/'
    manifest = json.loads(archive.read(layer + 'sonde47.json'))['layer']
    assert manifest['implementation_version'] == '48'
    assert manifest['library_path'] == './sonde47.so' and manifest['name'] == 'VK_LAYER_FH2_measure47'
    assert b'vkNegotiateLoaderLayerInterfaceVersion' in archive.read(layer + 'sonde47.so')
    for f in archive.namelist():
        if f.endswith(('.nav', '.pdr')):
            data = archive.read(f)
            assert data[:4] == (b'PDN1' if f.endswith('.nav') else b'PDR1')
            assert int.from_bytes(data[4:8], 'little') == int(re.search(r'-(\d+)\.', f).group(1))
with ZipFile(here / 'HorizonConnect-PartyDeck.zip') as patch, \
        tarfile.open(here.parent / 'HorizonConnect-PartyDeck-src.tar.gz') as original:
    assert not patch.testzip()
    for f in patch.namelist():
        if f.endswith('.py'):
            source = here / 'src/server' / f
            expected = source.read_bytes() if source.exists() else original.extractfile('source/server/' + f).read()
            compile(expected, f, 'exec')
        elif f.endswith('.dll'):
            expected = (here.parent / f).read_bytes()
        else:
            expected = (here / 'src' / f).read_bytes()
        assert patch.read(f) == expected, f
print('FH2 v48 archives, navigation, Vulkan and server sources verified.')
