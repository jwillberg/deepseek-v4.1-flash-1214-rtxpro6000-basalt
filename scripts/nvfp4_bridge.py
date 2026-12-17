"""DeepSeek V4.1 NVFP4 experiment. Read single-file v2/v3 with 0.8.0, write v2 with 0.7.3."""
from pathlib import Path
import argparse, importlib.util, json, shutil, sys, unittest

def setup(old, new):
    tools = old.resolve() / "tools"
    sys.path[:0] = [str(tools), str(tools / "convert")]
    import model_file, convert, checkpoint_deepseek41 as nv
    spec = importlib.util.spec_from_file_location("reader080", new.resolve() / "tools/model_file.py")
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    if (model_file.VERSION, reader.VERSION) != (2, 3):
        raise RuntimeError("Expected Basalt 0.7.3 and 0.8.0")
    def single(path):
        return reader.ModelFile(str(path), one_file=True)
    convert.ModelFile = nv.ModelFile = single
    return reader, nv, convert

def tests(reader):
    import test_checkpoint_deepseek41 as t
    class CrossVersion(t.DeepSeekCheckpointTest):
        def setUp(self):
            super().setUp()
            self.addCleanup(self.tmp.cleanup)
            base = reader.ModelFile(str(self.base))
            v3 = self.t / "base_v3.basalt"
            w = reader.ModelWriter(str(v3))
            for section in base.names():
                w.add_bytes(section,base.read(section))
            w.close()
            self.assertEqual(reader.ModelFile(str(v3)).version,3)
            self.base = v3
        def run_ck(self,*args,**kwargs):
            result = super().run_ck(*args,**kwargs)
            v2 = reader.ModelFile(result.path)
            self.assertEqual(v2.version,2)
            for section in v2.names():
                self.assertTrue(v2.verify(section), section)
            return result
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CrossVersion)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old",type=Path,required=True,help="Basalt 0.7.3 source")
    parser.add_argument("--new",type=Path,required=True,help="Basalt 0.8.0 source")
    parser.add_argument("--test",action="store_true")
    parser.add_argument("--base",type=Path)
    parser.add_argument("--checkpoint",type=Path)
    parser.add_argument("--out",type=Path,help="Omit to plan only. No overwrite or input deletion.")
    parser.add_argument("--workers",type=int,default=8)
    a=parser.parse_args()
    reader, nv, convert = setup(a.old,a.new)
    if a.test:
        return 0 if tests(reader) else 1
    if not a.base or not a.checkpoint or a.workers<1:
        parser.error("--base, --checkpoint and positive workers required")
    base=nv.ModelFile(a.base)
    if not base.verify("meta"):
        raise ValueError("BASE metadata checksum failed")
    meta=json.loads(base.read("meta"))
    if meta["arch"]!="deepseek41":
        raise ValueError("Expected a DeepSeek V4.1 pack")
    ck=nv.Shards(a.checkpoint,False,None)
    plan=nv.Plan(ck,meta)
    print(json.dumps(dict(base_version=base.version,base=meta["name"],layers=plan.n_layers,
       experts=plan.n_expert,expert_bytes=plan.blob*plan.n_layers*plan.n_expert,
       engram_bytes=meta["engram"]["rows"]*136,required=plan.files),indent=2))
    if a.out is None:
        return 0
    if a.out.exists() or a.out.is_symlink():
        raise FileExistsError(a.out)
    if any(not (a.checkpoint/f).is_file() or Path(f).name!=f for f in plan.files):
        raise ValueError("Missing or invalid checkpoint shards")
    if shutil.disk_usage(a.out.parent).free < (420<<30):
        raise OSError("Allow at least 420 GiB for output and scratch")
    for section in base.names():
        if not base.verify(section):
            raise ValueError("BASE hash mismatch: "+section)
    a.sections_from=str(a.base)
    a.out=str(a.out)
    a.checkpoint=str(a.checkpoint)
    a.name="DeepSeek-V4.1-Flash-1214 Heabsy NVFP4 with DSpark"
    a.stream_shards=a.force=a.dense_q8_0=False
    a.mtp_dense=None
    convert.from_checkpoint(a)
    out=nv.ModelFile(a.out)
    for section in out.names():
        if not out.verify(section):
            raise ValueError("Output hash mismatch: "+section)
    return 0

if __name__=="__main__":
    sys.exit(main())
