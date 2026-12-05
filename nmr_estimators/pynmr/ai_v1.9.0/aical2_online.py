"""Local listener for frozen AI v1.9.0 (calibration-aware, readout-span + Phase wing-gain inputs) beside Genesis (read-only).
Primary P: Phase mixC+mixD ensemble, Operating mixA+mixB ensemble (all sim-trained). Cross-check P_ideal (Phase only): network trained on ideal calibration.
Calibration block: last NCAL equilibrium sweeps per readout mode, accepted when their v1.7.0 P spread < SD_MAX pp. Before that,
and for hole-burnt sweeps, it reports v1.7.0."""
import sys, os, json, numpy as np
from unh_pol_estimator import listener as L
from unh_pol_estimator.online import AIOnline
FZ=os.environ.get('AI18_DIR',os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,FZ)
from ai18 import net2
MAN=json.load(open(os.path.join(FZ,'manifest.json')))
NCAL=int(os.environ.get('AICAL_NCAL','20')); SD_MAX=float(os.environ.get('AICAL_SDMAX','1.0'))
class AI18Online(AIOnline):
    ESTIMATOR='AI-1.9.0'
    def __init__(self,*a,**k):
        super().__init__(*a,**k)
        self.prim={m:[net2(m,os.path.join(FZ,f)) for f in MAN['primary'][m]] for m in ('Phase','Operating')}
        self.idl={m:[net2(m,os.path.join(FZ,f)) for f in MAN['crosscheck'].get(m,[])] for m in ('Phase','Operating')}
        self.buf={'Phase':[],'Operating':[]}; self.cal={}
    def process(self,msg):
        out=super().process(msg)
        if 'readout_mode' not in out: return out
        mm=out['readout_mode']; out['P_v170_pct']=out['P_pct']
        y=np.asarray(msg['raw'],float)/out['gain_removed']
        if out.get('flag_hole_burnt'): out['P_source']='v1.7.0-holeburnt'; return out
        if mm not in self.cal:
            self.buf[mm]=(self.buf[mm]+[(y,out['P_pct'])])[-NCAL:]
            sp=float(np.std([b[1] for b in self.buf[mm]])); out['cal_spread_pp']=sp
            if len(self.buf[mm])<NCAL or sp>SD_MAX: out['P_source']='v1.7.0 (calibrating)'; return out
            self.cal[mm]=np.mean([b[0] for b in self.buf[mm]],0)
            print('[ai1.9.0] %s calibration block accepted, v1.7.0 P spread %.2f pp'%(mm,sp),flush=True)
        C=self.cal[mm][None]; P=100*float(np.mean([f(y[None],C)[0] for f in self.prim[mm]]))
        out.update(P_pct=P,P_AI18_pct=P,P_source='AI-1.9.0')
        if self.idl[mm]: out['P_ideal_pct']=100*float(np.mean([f(y[None],C)[0] for f in self.idl[mm]]))
        return out
if __name__=='__main__':
    L.FIELDS=list(L.FIELDS)+['P_v170_pct','P_AI18_pct','P_ideal_pct','P_source','cal_spread_pp']; L.AIOnline=AI18Online; sys.exit(L.main(sys.argv[1:]))
