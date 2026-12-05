import sys,glob,json,numpy as np; sys.path.insert(0,'.'); from ai18 import net2
M=json.load(open('manifest.json')); out={}
for mm in ['Phase','Operating']:
    sets={'primary':M['primary'][mm]}; 
    if mm in M['crosscheck']: sets['crosscheck']=M['crosscheck'][mm]
    nets={k:[net2(mm,f) for f in v] for k,v in sets.items()}
    for fn in sorted(glob.glob('/home/ubuntu/work/dustin/step12_v45/b2_%s_cnarrow_q*_qs0*.npz'%mm)):
        tag=fn.split('cnarrow_')[1][:-4]
        if 'reg' in tag or '_s1_' in tag: continue
        R=np.load(fn); Yz=np.load(fn.replace('b2_','b2Y_')); nr,nt=R['P'].shape
        Y=Yz['Y'].reshape(nr*nt,-1).astype(float); C=np.repeat(Yz['Ycm'].astype(float),nt,0); P=R['P'].ravel()
        row=dict(V45=float(np.sqrt(np.mean((R['blkQ'].ravel()-P)**2))*100),v170=float(np.sqrt(np.mean((R['AI'].ravel()-P)**2))*100))
        for k,fs in nets.items(): e=(np.mean([f(Y,C) for f in fs],0)-P)*100; row[k]=float(np.sqrt(np.mean(e**2))); row[k+'_bias']=float(e.mean())
        out[mm+'|'+tag]=row; print(mm,tag,' '.join('%s %.3f'%(k,v) for k,v in row.items() if 'bias' not in k),flush=True)
json.dump(out,open('validation_round3.json','w'),indent=1)
