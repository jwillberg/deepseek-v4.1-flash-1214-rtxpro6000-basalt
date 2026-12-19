import os,tempfile,hashlib,copy,json
from pathlib import Path
from fetch_pack import assemble,NAME
items=[os.urandom(16384+i) for i in range(3)]
h=lambda x:hashlib.sha256(x).hexdigest()
raw=b''.join(items)
mf={'path':NAME,'size':len(raw),'sha256':h(raw),'parts':[dict(file=f'pack.part-{i+1:03}',size=len(a),sha256=h(a)) for i,a in enumerate(items)]}
def get(n,d):
    piece=int(n[-3:])-1
    calls.append(piece)
    value=items[piece]
    if corrupt==piece:value=value[::-1]
    p=d/n;p.write_bytes(value);return p
def fails(m):
    try: assemble(m,get,dest)
    except ValueError:return
    raise AssertionError('expected rejection')
with tempfile.TemporaryDirectory() as td:
    dest=Path(td)
    corrupt=1;calls=[]
    fails(mf)
    assert (dest/(NAME+'.partial')).read_bytes()==items[0] and not (dest/NAME).exists()
    corrupt=None;calls=[]
    path=assemble(mf,get,dest)
    assert calls==[1,2] and path.read_bytes()==raw
    fails(mf)
    assert path.read_bytes()==raw
    dest=dest/'new'
    z=copy.deepcopy(mf);z['parts'][0]['file']='../x';fails(z)
    z=copy.deepcopy(mf);z['sha256']='bad';fails(z)
    assert not (dest/NAME).exists()
    dest=dest/'more';dest.mkdir();(dest/(NAME+'.partial')).write_bytes(items[0]+items[1][:20])
    assert assemble(mf,get,dest).read_bytes()==raw
print("PASS: corrupt part, restart, overwrite, path, total checksum, interruption")
