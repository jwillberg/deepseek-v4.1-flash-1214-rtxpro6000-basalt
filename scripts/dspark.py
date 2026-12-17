"""Linux. Download only the drafter. Attach to a new clone using Basalt v0.8.0 sources."""
from pathlib import Path
import argparse, hashlib, subprocess, sys, shutil, tempfile, time
from urllib.request import Request, urlopen

SOURCE = "https://huggingface.co/jesdga/DeepSeek-V4.1-Flash-1214-Basalt/resolve/2370588d40897ed5d0c189e4bfad05edb5fddba0/DeepSeek-V4.1-Flash-1214-UD-IQ1_M.basalt"
OFFSET = 14680064
SIZE = 7959266880
DIGEST = "0b53005b39b0ef643b9b75c36a3c0283a80ad12da29f258e52f437021113c011"
BASE_HASH = "740ae8ba82d3fb29685cab63c99b9fc25e90f0098a77ea71602dc4190aed6aed"

def verify(path, expected):
    with path.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != expected:
            raise ValueError(f'SHA-256 mismatch: {path}')

def read_range(start, end):
    req = Request(SOURCE, headers={'Range':f'bytes={start}-{end}', 'Accept-Encoding':'identity'})
    with urlopen(req, timeout=120) as r:
        if r.status != 206 or not r.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/'):
            raise ValueError('Wrong HTTP byte range. Download stopped.')
        chunk = r.read(end-start+2)
        if len(chunk) != end-start+1:
            raise IOError('Incomplete range')
        return chunk

def fetch(path):
    if path.exists():
        verify(path, DIGEST)
        return
    temp = path.with_suffix('.partial')
    with temp.open('ab') as out:
        while out.tell() < SIZE:
            start = OFFSET + out.tell()
            end = min(start + 32*1024**2, OFFSET+SIZE) - 1
            for i in range(4):
                try:
                    block = read_range(start, end)
                    break
                except OSError:
                    if i == 3: raise
                    time.sleep(2**i)
            out.write(block)
            out.flush()
            print(f'{out.tell()/SIZE:.1%}', flush=True)
    verify(temp, DIGEST)
    temp.rename(path)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['probe','fetch','attach'])
    parser.add_argument('--dir', type=Path, default=Path.cwd())
    parser.add_argument('--base',type=Path)
    parser.add_argument('--source',type=Path,help='Basalt v0.8.0 source directory')
    args=parser.parse_args()
    if args.mode=='probe':
        h=read_range(OFFSET, OFFSET+131071)
        if h[:4]!=b'GGUF' or b'dflash' not in h: raise ValueError('Wrong drafter')
        print('DSpark GGUF header OK. Full hash is checked by fetch.')
        return
    d=args.dir.resolve()
    drafter=d/'1214-dspark.gguf'
    if args.mode=='fetch':
        d.mkdir(exist_ok=True,parents=True)
        fetch(drafter)
        return
    if not args.base or not args.source: parser.error('attach needs --base and --source')
    src=args.source.resolve()
    base=args.base.resolve(strict=True)
    conv=src/'tools/convert/convert.py'
    if not conv.is_file(): raise FileNotFoundError(conv)
    verify(drafter,DIGEST)
    verify(base,BASE_HASH)
    out=Path(tempfile.mkdtemp(prefix='mix256-dspark-',dir=d))
    clone=out/'Mix256-1214-DSpark.basalt'
    if shutil.disk_usage(out).free < SIZE+2*1024**3: raise OSError('Need space for drafter and metadata')
    print('New experiment:',out,flush=True)
    try:
        subprocess.run(['cp','--reflink=always','--',str(base),str(clone)],check=True)
    except subprocess.CalledProcessError:
        if shutil.disk_usage(out).free < base.stat().st_size+SIZE+2*1024**3:
            raise OSError('Need approx. 358 GB for a separate, non-reflink copy')
        shutil.copyfile(base,clone)
    if clone.samefile(base): raise ValueError('Unsafe clone')
    subprocess.run([sys.executable,str(conv),'--dspark',str(drafter),'--into',str(clone),
                    '--undo-dir',str(out/'undo')],cwd=src,check=True)
    print('PACK:',clone)

if __name__=='__main__': main()
