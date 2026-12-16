"""Fresh fixed-weight check after development. Never called by training."""
from fit import ROOT, Response, json, materials, np, torch, score_materials
from refine import profiles
from hashlib import sha256

def main():
    data=(ROOT/'Train/weights.json').read_bytes()
    weights=json.loads(data)
    net=Response(len(weights['input.bias']))
    net.load_state_dict({k:torch.tensor(v) for k,v in weights.items()})
    net.eval()
    # Verify disjoint static, absolute sliding, sliding fraction, surface
    # and rolling values with respect to training and development data.
    audit=materials('audit')
    for earlier in [materials(s) for s in ('train','valid','test')]+[profiles(True),profiles(False)]:
        for col in range(4):
            assert not np.isclose(earlier[:,col,None],audit[None,:,col]).any()
        assert not np.isclose((earlier[:,1]/earlier[:,0])[:,None],audit[:,1]/audit[:,0]).any()
    print('weights',sha256(data).hexdigest())
    score_materials(net,'audit',50,'audit.csv')

if __name__=='__main__':
    main()
