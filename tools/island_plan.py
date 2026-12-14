"""Transporta os planos de entrada na ilha e da perseguição sem usar cheats."""
import argparse, re, json
from campaign_drive import drive, QA, ROOT
from campaign_loss import loss_report

def replay(source, tag, first, last, begin=None, alter=None):
    meta=json.loads((ROOT/'analysis/campaign-start/island2/chain.json').read_text())
    start=int(source.split('/')[-1])
    rows=meta['parts']
    i=next(n for n,(k,a,z) in enumerate(rows) if k=='ng/'+first)
    j=next(n for n,(k,a,z) in enumerate(rows) if k=='ng/'+last)
    delta=start-(begin or (rows[i][1]-1))
    for k,(name,lo,hi) in enumerate(rows[i:j+1]):
        stop=hi+delta
        plan=(QA/name/'route.plan').read_text(encoding='ascii')
        if not k and begin:
            plan=plan[plan.index('at '+str(begin+1)+'\n'):]
        if alter: plan=alter(name,plan)
        plan=re.sub(r'(?m)^at (\d+)',lambda m:'at '+str(int(m[1])+delta),plan)
        dest='ng/'+tag+str(k)
        info=drive(dest,stop,state=QA/(source+'.ps2st'),plan=plan,saves=[stop],testcfg=True)
        trace=(QA/dest/'err.log').read_text(errors='replace')
        loss=loss_report(trace)
        print(name,dest,info['end'],loss['no_loss'],loss['first_dead'],flush=True)
        if not loss['no_loss'] or not info['complete']:break
        source=dest+'/'+str(stop)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source')
    p.add_argument('tag')
    p.add_argument('first')
    p.add_argument('last')
    p.add_argument('--begin', type=int)
    a=p.parse_args()
    replay(a.source,a.tag,a.first,a.last,a.begin)

