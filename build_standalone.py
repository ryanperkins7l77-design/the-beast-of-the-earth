"""Build portable Python 3.10+ accelerator zipapp; no credentials bundled."""
import pathlib, tempfile, shutil, zipapp, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parent
MODULES=("beast_runner.py","adaptive_data_flow.py","connection_guard.py","direct_providers.py","free_model_pool.py","accelerator_scheduler.py")
def main():
    output=ROOT/"dist"/"beast-5x.pyz"
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage=pathlib.Path(tmp)
        for name in MODULES:
            shutil.copyfile(ROOT/name,stage/name)
        (stage/"__main__.py").write_text("import runpy\nrunpy.run_module('beast_runner',run_name='__main__')\n",encoding="utf-8")
        zipapp.create_archive(stage,output,interpreter="/usr/bin/env python3",compressed=True)
    subprocess.run([sys.executable,str(output),"--self-test"],check=True)
    print(output)
if __name__=="__main__":
    main()
