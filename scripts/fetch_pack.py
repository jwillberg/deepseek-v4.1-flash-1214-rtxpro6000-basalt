"""Download a pinned, verified Basalt transport without keeping a second full copy."""
import argparse,hashlib,json,os,re,shutil,tempfile
from pathlib import Path
EMPTY=hashlib.sha256
NAME='Heabsy-1214-NVFP4-DSpark.basalt'
def check(cond,label):
    if not cond: raise ValueError(label)
def filehash(f,size,also=None):
    h=EMPTY()
    while size>0:
        data=f.read(min(8<<20,size))
        check(data,'short read')
        h.update(data)
        if also is not None:also.update(data)
        size-=len(data)
    return h.hexdigest()
def assemble(manifest,get,dest):
    check(manifest['path']==NAME,'unexpected output')
    parts=manifest['parts']
    check(0<len(parts)<=256 and sum(x['size'] for x in parts)==manifest['size'],'length')
    for i,r in enumerate(parts):
        check(r['file']==f'pack.part-{i+1:03}' and 0<r['size']<=16<<30,'bad part')
    dest.mkdir(parents=True,exist_ok=True)
    target=dest/NAME
    progress=dest/(NAME+'.partial')
    check(not target.exists() and not target.is_symlink(),'output exists')
    fd=os.open(progress,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'r+b') as out:
        import fcntl
        fcntl.flock(out,fcntl.LOCK_EX|fcntl.LOCK_NB)
        st=os.fstat(fd)
        check(st.st_nlink==1 and st.st_size<=manifest['size'],'unexpected partial')
        whole=EMPTY()
        for i,r in enumerate(parts):
            pos=out.tell()
            if st.st_size>=pos+r['size']:
                check(filehash(out,r['size'],whole)==r['sha256'],'invalid prior part')
                continue
            with tempfile.TemporaryDirectory(dir=dest,prefix='basalt-') as tmp:
                check(shutil.disk_usage(dest).free>2*r['size'],'insufficient space')
                src=get(r['file'],Path(tmp))
                check(src.stat().st_size==r['size'],'download size')
                h=EMPTY()
                try:
                    with src.open('rb') as f:
                        while data:=f.read(8<<20):
                            out.write(data)
                            h.update(data);whole.update(data)
                    check(h.hexdigest()==r['sha256'],'invalid '+r['file'])
                    out.flush();os.fsync(fd)
                except BaseException:
                    out.truncate(pos)
                    raise
            print(f"{i+1}/{len(parts)} verified",flush=True)
        check(out.tell()==manifest['size'] and whole.hexdigest()==manifest['sha256'],'file checksum')
        os.link(progress,target)
        progress.unlink()
    return target
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',default='jwillberg/DeepSeek-V4.1-Flash-1214-NVFP4-DSpark-Basalt')
    p.add_argument('--revision',default='0aa5d163a4b900d73e562f2399a97f61aad649ca')
    p.add_argument('--manifest-sha256',default='16f7ba838bc0fc398e6ba1717bfb491205660df72b40dbdf3c938e73e9074cbd')
    p.add_argument('--dir',default='models',type=Path)
    a=p.parse_args()
    check(re.fullmatch('[a-f0-9]{40}',a.revision),'pin an exact Hub commit')
    from huggingface_hub import hf_hub_download
    def get(name,folder):
        return Path(hf_hub_download(a.repo,name,revision=a.revision,local_dir=folder))
    license_dir=a.dir/('notices-'+a.revision)
    m=get('manifest.json',license_dir).read_bytes()
    check(EMPTY(m).hexdigest()==a.manifest_sha256,'manifest checksum')
    for k in ('CHANGES.md','LICENSE.md','THIRD_PARTY_NOTICES','LICENSE-MIT-DeepSeek'):
        get(k,license_dir)
    print(assemble(json.loads(m),get,a.dir))
if __name__=='__main__':main()
