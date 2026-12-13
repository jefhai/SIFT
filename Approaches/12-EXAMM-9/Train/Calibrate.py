"""Sweep the motion classifier's final intercept on validation data. No test examples."""
from Fit import *
from Graph import Exchange
@t.no_grad()
def calibrate():
    net=Motion()
    net.load_state_dict(t.load(root/'joint.pt',weights_only=True))
    bias=net.head[-1].bias[-1].clone()
    with (source/'Results'/'gate.csv').open('w',newline='') as stream:
        log=csv.writer(stream)
        log.writerow('split cut active_fraction moving_recall false_positive_rate mean_mm rms_mm'.split())
        for name,rows in [('dem',corpus('valid')),('panel',plates('valid'))]:
            out=[]
            for x in rows.split(640):
                y,l,_=net(x)
                out.append((y,l,x[:,:,-3:]))
            y,l,target=[t.cat(a) for a in zip(*out)]
            moving=norm(target)>.035
            for i in range(9):
                cut=i*.5
                live=l>cut
                err=norm(y*vec(live)-target)
                vals=[live.float().mean(),live[moving].float().mean(),live[~moving].float().mean(),err.mean(),err.square().mean().sqrt()]
                log.writerow([name,cut]+[v.item() for v in vals])
                print(name,cut,[round(v.item(),5) for v in vals])
                net.head[-1].bias[-1]=bias-cut
                save(net,'cal'+str(i))
            net.head[-1].bias[-1]=bias
if __name__=='__main__':calibrate()
