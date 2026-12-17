"""Post-training D3D11 parity on 16 full sequences. No gradients or selection."""
from pathlib import Path
import numpy as np,json,sys,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"NativeContacts"))
from compile_cell import compare
HERE=Path(__file__).resolve().parent
work=Path(sys.argv[1]).resolve()
cpp=(HERE.parents[1]/'19-EXAMM-16/Bench/Parity.cpp').read_text()
def verify():
    v,name=20,'Cell'
    cell=HERE.parent/'Train'
    graph,_=compare(cell)
    i,L=graph['inputs'],graph['fitness_steps']
    data=np.fromfile(cell/'reference.bin',dtype='<f8').reshape(16,L,i+4)
    f=work/'D3D'/str(v)
    (f/'Bench').mkdir(parents=True,exist_ok=True)
    x=np.zeros((16,L,12),dtype=np.float32)
    x[:,:,:i]=data[:,:,:i]
    x.tofile(f/'input.bin')
    a=cpp.replace('count=330*48,bytes=2*count','count=16*'+str(L)+',bytes=count').replace('(330+63)/64','1')
    (f/'Replay.cpp').write_text(a)
    c=(cell/(name+'.hlsl')).read_text()
    func='Response res=response20(r.x,r.y,float4(r.z.xyz,h.x));float4 k=res.law;h.x=res.h;'
    hlsl='struct Response{float4 law;float h;};\n'+c+"""
struct Row {float4 x,y,z;};
struct Result {float4 k,h;};
StructuredBuffer<Row> src : register(t0);
RWStructuredBuffer<Result> outputRows : register(u0);
[numthreads(16,1,1)]
void TestContact(uint id:SV_DispatchThreadID){
    float4 h=0;
    [loop]for(uint t=0;t<LENGTH;t++){
        uint idx=id*LENGTH+t;
        Row r=src[idx];
        CALC
        outputRows[idx].k=k;outputRows[idx].h=h;
    }
}
"""
    (f/'Bench'/'Parity.hlsl').write_text(hlsl.replace('LENGTH',str(L)).replace('CALC',func))
    subprocess.run([sys.argv[2],'-O2','-std=c++20','-static','-municode','Replay.cpp','-ld3d11','-ld3dcompiler_47','-o','Replay.exe'],cwd=f,check=True)
    subprocess.run([f/'Replay.exe','input.bin','output.bin'],cwd=f,check=True)
    got=np.fromfile(f/'output.bin',dtype='<f4').reshape(16,L,8)
    expected=np.clip(np.array([.5,.9,.5,.5])+data[:,:,i:]*np.array([.5,.25,10/3,5/3]),0,1)
    expected.astype('<f4').tofile(f/'expected.bin')
    err=float(abs(got[:,:,:4]-expected).max())
    print(v,'D3D max error',err)
    assert err<1e-4 and np.isfinite(got).all()
    (work/'d3d.json').write_text(json.dumps(dict(sequences=16,steps=L,max_error=err),indent=2)+'\n')


verify()
