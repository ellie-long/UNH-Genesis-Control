"""AI v1.9.0 (frozen 2026-12-04, local only): calibration-aware networks. Inputs: projected test sweep, projected calibration
mean (20 equilibrium sweeps), 9 readout-span scalars; Phase checkpoints with gn=1 divide the test sweep by the wing amplitude ratio.
Trained on simulation only (known simulated P)."""
from collections import OrderedDict
import os, numpy as np, torch, torch.nn as nn
def _data_dir():
    if os.environ.get('UNH_DATA'): return os.environ['UNH_DATA']
    import unh_pol_estimator
    return os.path.join(os.path.dirname(unh_pol_estimator.__file__),'data')+os.sep
D=_data_dir()
VERSION='1.9.0'
class Cal2(nn.Module):
    def __init__(s,ns=9,wide=0):
        super().__init__()
        s.l1=nn.Linear(902+ns,256); L=[nn.GELU(),nn.Linear(256,192),nn.GELU(),nn.Linear(192,128),nn.GELU(),nn.Linear(128,64),nn.GELU(),nn.Linear(64,1)]
        s.rest=nn.Sequential(OrderedDict((str(i+2),l) for i,l in enumerate(L)))
    def forward(s,x,z): return s.rest(s.l1(torch.cat([x.flatten(1),z],1)))
def net2(mm,f):
    ck=torch.load(f,map_location='cpu',weights_only=True); assert not int(ck.get('wide',0)); m=Cal2(); m.load_state_dict(ck['state']); m.eval()
    r=np.load(D+'readout_%s.npz'%mm); QB=r['QB']; s1=float(r['s1']); WG=(r['freq_mhz']<31.58)|(r['freq_mhz']>31.81)
    pr=lambda X:(X-(X@QB)@QB.T)/s1/100
    def g(Y,C):
        if ck.get('gn',0):
            gh=np.sum(Y[:,WG]*C[:,WG],1)/np.sum(C[:,WG]**2,1); gh=np.where(np.abs(gh-1)<.06,gh,1.0)[:,None]
        else: gh=1
        x=torch.from_numpy(((np.stack([pr(Y)/gh,pr(C)],1)-ck['mean'].numpy())/ck['std'].numpy()).astype(np.float32))
        a=Y@QB/s1; b=C@QB/s1; z=torch.from_numpy(((np.concatenate([a,b,(a-b)*30],1)-ck['zm'].numpy())/ck['zs'].numpy()).astype(np.float32))
        with torch.no_grad(): return m(x,z).numpy()[:,0]*ck['tsc']
    return g
