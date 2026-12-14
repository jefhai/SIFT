"""Build two isolated D3D11 runners without touching the long-run shader or cache."""
from pathlib import Path
import argparse
import shutil
import subprocess

LONG = Path(__file__).resolve().parent.parent / "Long"


def variant(shader):
    # With weight zero the network receives its original duplicate input.
    changes = [
        ("float count=0,mass=0,near=0;", "float count=0,mass=0,near=0,closing=0;"),
        ("normal+=n*(w*dot(v,n));", "float radial=w*dot(v,n);\n                normal+=n*radial;\n                closing+=radial;"),
        ("normal/=transfer.z+mass;", "normal/=transfer.z+mass;\n        closing/=transfer.z+mass;"),
        ("normal.y,length(normal),dot(inner,wall)", "normal.y+shape.w*(closing-normal.y),length(normal),dot(inner,wall)"),
    ]
    for before, after in changes:
        if shader.count(before) != 1:
            raise ValueError("Unexpected base shader near " + before)
        shader = shader.replace(before, after)
    return shader


def build(compiler, dest):
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    for src, libs in [('Compile',['-ld3dcompiler_47']), ('Runner',['-ld3d11'])]:
        subprocess.run([compiler,'-std=c++20','-O3','-static',LONG/(src+'.cpp'),'-o',
                        dest/(src+'.exe'),*libs],check=True)
    code = (LONG/'Sand.hlsl').read_text()
    for label, source in [('Original',code), ('Pilot',variant(code))]:
        folder = dest/label
        folder.mkdir()
        (folder/'Sand.hlsl').write_text(source,encoding='utf8',newline='\n')
        shutil.copyfile(LONG/'Graph.hlsl',folder/'Graph.hlsl')
        shutil.copyfile(dest/'Runner.exe',folder/'Runner.exe')
        subprocess.run([dest/'Compile.exe',folder],cwd=folder,check=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('compiler')
    cli.add_argument('dest',type=Path)
    build(**vars(cli.parse_args()))
