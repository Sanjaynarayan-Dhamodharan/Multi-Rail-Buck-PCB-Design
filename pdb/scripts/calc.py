"""Design calculations for the 5-rail buck PDB (TPS54560 / TPS54360).
Equations: TPS54360/TPS54560 datasheet (SLVSBC... ) section 'Detailed design procedure'."""
import math, json
E96=[1.00,1.02,1.05,1.07,1.10,1.13,1.15,1.18,1.21,1.24,1.27,1.30,1.33,1.37,1.40,1.43,1.47,1.50,1.54,1.58,1.62,1.65,1.69,1.74,1.78,1.82,1.87,1.91,1.96,2.00,2.05,2.10,2.15,2.21,2.26,2.32,2.37,2.43,2.49,2.55,2.61,2.67,2.74,2.80,2.87,2.94,3.01,3.09,3.16,3.24,3.32,3.40,3.48,3.57,3.65,3.74,3.83,3.92,4.02,4.12,4.22,4.32,4.42,4.53,4.64,4.75,4.87,4.99,5.11,5.23,5.36,5.49,5.62,5.76,5.90,6.04,6.19,6.34,6.49,6.65,6.81,6.98,7.15,7.32,7.50,7.68,7.87,8.06,8.25,8.45,8.66,8.87,9.09,9.31,9.53,9.76]
E12=[1.0,1.2,1.5,1.8,2.2,2.7,3.3,3.9,4.7,5.6,6.8,8.2]
def snap(v,series=E96):
    best=None
    for dec in range(-2,9):
        for s in series:
            c=s*10**dec
            if best is None or abs(math.log(c/v))<abs(math.log(best/v)): best=c
    return best
def fmt(v):
    for u,m in (('M',1e6),('k',1e3),('',1)):
        if v>=m: 
            s=('%g'%round(v/m,3)); return s+u
    return '%g'%v
def fmtc(v):
    for u,m in (('uF',1e-6),('nF',1e-9),('pF',1e-12)):
        if v>=m*0.999: return ('%g'%round(v/m,3))+u
VREF=0.8; GMEA=97e-6; GMPS=12.0
VIN_NOM=48; VIN_MAX=60
rails=[
 dict(n=1,name='+28V',   vout=28.0, iout=5.0,  ic='TPS54560',fsw_t=400e3, cout=(4,22e-6,0.35)),
 dict(n=2,name='+12V',   vout=12.0, iout=4.0,  ic='TPS54560',fsw_t=400e3, cout=(3,22e-6,0.50)),
 dict(n=3,name='+24V',   vout=24.0, iout=0.82, ic='TPS54360',fsw_t=400e3, cout=(2,10e-6,0.40)),
 dict(n=4,name='+5V_1A', vout=5.0,  iout=1.0,  ic='TPS54360',fsw_t=300e3, cout=(2,22e-6,0.60)),
 dict(n=5,name='+5V_2A5',vout=5.0,  iout=2.5,  ic='TPS54360',fsw_t=300e3, cout=(3,22e-6,0.60)),
]
out=[]
for r in rails:
    # switching frequency / RT
    rt=snap(101756*(r['fsw_t']/1e3)**-1.008*1e3)
    fsw=92417*(rt/1e3)**-0.991*1e3
    # feedback divider (RLS = 10k)
    rls=10e3 if r['n']!=3 else 10e3
    rhs_ideal=rls*(r['vout']-VREF)/VREF
    rhs=snap(rhs_ideal)
    vout_act=VREF*(1+rhs/rls)
    # inductor
    kind=0.3 if r['n']<=2 else 0.4
    lmin=r['vout']*(VIN_MAX-r['vout'])/(VIN_MAX*kind*r['iout']*fsw)
    # preferred values
    pref=[3.3,4.7,6.8,8.2,10,12,15,18,22,27,33,39,47,56,68,82,100,120,150,220]
    L=min([p for p in pref if p*1e-6>=lmin*0.95])*1e-6
    dI=r['vout']*(1-r['vout']/VIN_MAX)/(L*fsw)
    ipk=r['iout']+dI/2
    irms=math.sqrt(r['iout']**2+dI**2/12)
    # output cap
    n,c0,keep=r['cout']; ceff=n*c0*keep
    ripple=dI/(8*fsw*ceff)
    # compensation: fc = fsw/25
    fc=fsw/25
    rc_i=2*math.pi*fc*ceff*r['vout']/(GMEA*VREF*GMPS)
    rc=snap(rc_i)
    ro=r['vout']/r['iout']
    cc_i=ro*ceff/rc
    cc=snap(cc_i*1e12,E12)*1e-12
    cf_i=1/(math.pi*rc*fsw)   # pole at fsw/2
    cf=max(snap(cf_i*1e12,E12),10)*1e-12
    # UVLO: start ~36 V, stop ~32 V
    ihys=3.4e-6; ven=1.2; ip=1.0e-6
    r1=snap((36-32)/ihys); r2=snap(ven/((36-ven)/r1+ip))
    # input cap ripple
    D=r['vout']/VIN_NOM; icin=r['iout']*math.sqrt(D*(1-D))
    ton_min=r['vout']/(VIN_MAX*fsw)
    d=dict(rail=r['n'],name=r['name'],ic=r['ic'],vout=r['vout'],iout=r['iout'],fsw_kHz=round(fsw/1e3,1),RT=fmt(rt),
      RHS=fmt(rhs),RLS=fmt(rls),vout_actual=round(vout_act,3),L_min_uH=round(lmin*1e6,2),L_uH=L*1e6,dI=round(dI,2),Ipk=round(ipk,2),Irms=round(irms,2),
      Cout_eff_uF=round(ceff*1e6,1),Vripple_mV=round(ripple*1e3,1),fc_kHz=round(fc/1e3,1),Rc=fmt(rc),Cc=fmtc(cc),Cf=fmtc(cf),
      UVLO_R1=fmt(r1),UVLO_R2=fmt(r2),Cin_ripple_Arms=round(icin,2),ton_min_ns=round(ton_min*1e9,0),duty_nom=round(D,3),Pout_W=round(r['vout']*r['iout'],1))
    out.append(d)
    print(json.dumps(d))
json.dump(out,open('rails.json','w'),indent=1)
