"""Fast two-site butanol full-circuit forward model (matches repo match_butanol.node_basis)."""
import numpy as np
from dataclasses import replace
from .circuit import Circuit, node_voltage, resonator_impedance
from .lineshape import powder_complex, spin_weights
REF=32.7
class Model:
    def __init__(self, f, fixed_circuit, p, nphi=64, dx=0.02):
        self.f=np.asarray(f,float); self.dx=dx; self.p=dict(p); self.c0=Circuit(**fixed_circuit); self.nphi=nphi
        self.set_material(p); self.set_tune(p['log10_tune_capacitance_pf'])
    def set_tune(self, l10):
        self.c=replace(self.c0,tune_capacitance_f=10**l10*1e-12)
    def set_material(self, p):
        self.p.update(p); p=self.p
        df=self.f[1]-self.f[0]; self.fine_step=df*self.dx
        self.grid=np.arange(self.f[0]-0.2, self.f[-1]+0.2, self.fine_step)
        x=self.grid-p['center_mhz']; s=p['split_mhz']; so=s*p['od_split_ratio']; hw=s*p['g']
        amp=10**p['log10_signal_scale_cgs']*s
        f1=(1-p['od_fraction'])/s; f2=p['od_fraction']/so
        self.Kp=amp*(f1*powder_complex(x/s,1,p['eta'],hw/s,self.nphi)+f2*powder_complex(x/so,1,p['eta_od'],hw/so,self.nphi))
        self.Km=amp*(f1*powder_complex(x/s,-1,p['eta'],hw/s,self.nphi)+f2*powder_complex(x/so,-1,p['eta_od'],hw/so,self.nphi))
    def chi(self, P, shift=0.0, scale=1.0):
        wp,wm=spin_weights(P)
        pos=(self.f-shift-self.grid[0])/self.fine_step
        i=np.clip(pos.astype(int),0,len(self.grid)-2); t=pos-i
        kp=self.Kp[i]*(1-t)+self.Kp[i+1]*t; km=self.Km[i]*(1-t)+self.Km[i+1]*t
        return scale*(wp*kp+wm*km)
    def u(self, P, shift=0.0, scale=1.0, phase_slope=None, phase_curv=None):
        c=self.c; ch=self.chi(P,shift,scale) if P is not None else 0.
        u=node_voltage(resonator_impedance(self.f*1e6,c,ch),c.drive_v,c.drive_resistance_ohm,c.input_resistance_ohm)
        ps=self.p['phase_slope_rad_per_mhz'] if phase_slope is None else phase_slope
        pc=self.p['phase_curvature_rad_per_mhz2'] if phase_curv is None else phase_curv
        dfm=self.f-c.reference_hz/1e6
        return u*np.exp(1j*(ps*dfm+pc*dfm**2))
    def basis(self,*a,**k):
        u=self.u(*a,**k); return np.column_stack([u.real,u.imag,np.ones_like(self.f)])
