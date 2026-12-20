#!/usr/bin/env python3
"""Stage a pinned upstream release or report drift. Never patch a working checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import os
import sys

HERE = Path(__file__).resolve().parent
M = json.loads((HERE/'manifest.json').read_text())
def sha(path):
    if path.is_symlink():
        raise ValueError(f'Unexpected symlink {path}')
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None

def drift(tree,field):
    if not (tree/'CMakeLists.txt').is_file():
        raise ValueError('Expected unpacked Basalt sources')
    return [(v['part'],name) for name,v in M['files'].items()
            if sha(tree/name)!=v[field]]

def verify(tree,field):
    errors=drift(tree,field)
    for group,path in errors:
        print(group, path, file=sys.stderr)
    if errors:
        sys.exit(f'{len(errors)} source mismatches ({field})')
    print(f'{field} verified for {len(M["files"])} paths')

def stage(src,output,stock):
    if sha(src)!=M['archive']:
        sys.exit('Source archive differs from approved release')
    names=sorted(p.name for p in HERE.glob('*.patch'))
    if names!=sorted(M['patches']) or any(sha(HERE/n)!=M['patches'][n] for n in names):
        sys.exit('Patch set does not match the manifest')
    if output.is_symlink() or output.exists():
        sys.exit(f'Refusing to overwrite {output}')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        tree=Path(temp)/'src'
        tree.mkdir()
        subprocess.run(['tar','-xzf',str(src),'-C',str(tree),'--strip-components=1'],check=True)
        verify(tree,'before')
        if not stock:
            for name in names:
                print('Checking',name,flush=True)
                subprocess.run(['patch','-s','-p1','-F0','-f','-i',str(HERE/name)],cwd=tree,check=True)
            verify(tree,'after')
            if any(tree.rglob('*.rej')) or any(tree.rglob('*.orig')):
                sys.exit('Patch rejects or unexpected backup files')
        os.rename(tree,output)
        print(output)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--audit',type=Path,help='check unpacked upstream source before patching, read only')
    p.add_argument('--verify',type=Path,help='verify patched source hashes, read only')
    p.add_argument('--archive',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--stock',action='store_true')
    a=p.parse_args()
    if a.audit:
        verify(a.audit,'before')
    elif a.verify:
        verify(a.verify,'after')
    elif a.archive and a.output:
        stage(a.archive,a.output,a.stock)
    else:
        p.error('supply --audit, --verify or both --archive and --output')
