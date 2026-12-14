"""Publish the pinned payload, notices and corresponding source in one release."""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile, ZipInfo, ZIP_STORED


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def build(row, folder):
    name = row['file']
    asset = folder / row.get('output_name', name)
    with urlopen(row['url'], timeout=90) as response:
        payload = response.read(row['size'] + 1)
    if len(payload) != row['size'] or hashlib.sha256(payload).hexdigest() != row['sha256']:
        raise ValueError(f'Unexpected upstream bytes: {name}')
    asset.write_bytes(payload)
    if 'members' in row:
        original = asset
        asset = folder / row['output']
        with ZipFile(original) as src, ZipFile(asset, 'w') as dst:
            for member in row['members']:
                info = ZipInfo(member)
                info.create_system = 3
                info.external_attr = 0o644 << 16
                dst.writestr(info, src.read(member), compress_type=ZIP_STORED)
        original.unlink()
        if sha(asset) != row['output_sha256']:
            raise ValueError('Filtered archive differs from the catalogue')
    if 'source' in row:
        with tempfile.TemporaryDirectory() as work:
            checkout = Path(work) / 'source'
            run('git', 'clone', '--quiet', '--depth=1', '--branch', row['ref'], row['source'], str(checkout))
            if run('git', '-C', str(checkout), 'rev-parse', 'HEAD') != row['commit']:
                raise ValueError('Upstream tag moved')
            if row.get('submodules'):
                run('git', '-C', str(checkout), 'submodule', 'update', '--init', '--recursive', '--jobs', '4')
            source_archive = folder / 'sources.tar.gz'
            def source_only(member):
                return None if '.git' in Path(member.name).parts else member
            with tarfile.open(source_archive, 'w:gz') as out:
                out.add(checkout, arcname='source', filter=source_only)
    if row.get('source_files'):
        with tempfile.TemporaryDirectory() as work, tarfile.open(folder / 'debian-source.tar', 'w') as archive:
            for source in row['source_files']:
                local = Path(work) / source['file']
                with urlopen(source['url'], timeout=90) as stream:
                    data = stream.read(source['size'] + 1)
                if len(data) != source['size'] or hashlib.sha256(data).hexdigest() != source['sha256']:
                    raise ValueError(f'Invalid Debian source: {local.name}')
                local.write_bytes(data)
                archive.add(local, arcname=local.name)
    for notice in row.get('notices', []):
        path = Path('notices') / notice
        if path.is_file():
            data = path.read_bytes()
        else:
            data = gzip.decompress(base64.b64decode(Path(str(path) + '.gz.b64').read_bytes()))
        (folder / path.name).write_bytes(data)
    totals = [f'{sha(p)}  {p.name}' for p in sorted(folder.iterdir())]
    (folder / 'SHA256SUMS').write_text('\n'.join(totals) + '\n')
    return asset


def main():
    rows = json.loads(Path('catalogue.json').read_text())
    repo = os.environ['GITHUB_REPOSITORY']
    for row in rows:
        tag = row['tag']
        name = row.get('output', row.get('output_name', row['file']))
        expected = row.get('output_sha256', row['sha256'])
        check = subprocess.run(['gh','release','view',tag,'-R',repo,'--json','assets,isDraft,name'],
                               capture_output=True, text=True)
        if check.returncode == 0:
            release = json.loads(check.stdout)
            assets = {a['name']: a['digest'] for a in release['assets']}
            if release['isDraft'] or assets.get(name) != 'sha256:' + expected or 'SHA256SUMS' not in assets:
                raise ValueError(f'Existing release needs review: {tag}')
            if release['name'] != row['title']:
                run('gh','release','edit',tag,'-R',repo,'--title',row['title'])
            continue
        if '404' not in check.stderr and 'release not found' not in check.stderr.lower():
            raise RuntimeError(check.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build(row, folder)
            run('gh','release','create',tag,'-R',repo,'--target',os.environ['GITHUB_SHA'],
                '--title',row['title'],'--notes',row.get('notes', row['url']),'--latest=false',*map(str,sorted(folder.iterdir())))


if __name__ == '__main__':
    main()
