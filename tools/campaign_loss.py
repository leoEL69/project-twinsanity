"""Checagens de sobrevivência para o log completo de um replay de controle."""
from itertools import pairwise
import re

def loss_report(log):
    restarts=[int(v) for v in re.findall(r'game state @ boundary (\d+): Restarting ',log)]
    failures=[int(v) for v in re.findall(r'\[cs.starts\] b (\d+): [^\n]*? runs 4895 ',log)]
    partners=[int(v) for v in re.findall(r'\[cs.starts\] b (\d+): [^\n]*?act_CORTEX\d* r0 runs 1621 ',log)]
    probes=[tuple(map(int,m)) for m in re.findall(
        r'^\[probe\] @(\d+) pos [^\n]*? dead (\d+) [^\n]*? gstate (\d+) [^\n]*? lives (\d+)',log,re.M)]
    lives=[(k,n) for k,dead,g,n in probes if g==12]
    changes=[[k,prev,n] for (_,prev),(k,n) in pairwise(lives) if prev!=n]
    deaths=[k for k,dead,g,n in probes if dead and g==12]
    return dict(restarts=restarts,partner_1621=partners,failures_4895=failures,life_changes=changes,
                life_range=[min(n for k,n in lives),max(n for k,n in lives)] if lives else None,
                playing_samples=len(lives),dead_samples=len(deaths),first_dead=deaths[:1],
                no_loss=bool(lives) and not (restarts or failures or partners or deaths or any(a>b for k,a,b in changes)))

