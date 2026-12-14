"""Confere as transições da campanha. Aceita salas opcionais e visitas repetidas."""
import argparse
import hashlib
import zipfile
import json
import re
from campaign_start import ROOT, OUT, sha256
from campaign_loss import loss_report

# Cada linha começa e termina numa área realmente observada. As entradas de
# cartão de teste e o retorno ao laboratório têm relógios independentes.
PATHS = [
    """beach huba hubb highpath bossarea cavent tunnel01 cryscave tunnel02 nitrocav
    antfight cavbridg tunnel03 cortthro escape cavrnend hubd docent docamok1 docamok2
    docamok3 docamok4 l03river l03creep l03beach l03stock l03chase totemex hubd
    pier hubboat1 labext caveent bergint bergcorr bergext ukafight ukatrans labext
    labint labext ptcorr psycho ptexit labext slipent l05start l05roids l05chasa
    l05chasb l05river l05grind l05brawl gpa01 gpa02 gpa03 gpa04 gpa05 gpa06 gpa07
    gpa08 gpa09 gpa10 gpa11 gpa12 labext ptcorr psycho ptcorr labext airship sch_hub
    slk01 boiler_1""",
    "boiler_1 boiler_2 boiler_x boiler_3 boiler_x boiler_4 boiler_5 boiler_6",
    """boiler_6 boil2lck sch_hub crashent crgpa01 crgpa02 crgpa03 crgpa04 crgpa05
    crgpa06 crlib crgpa07 crgpa08 cogpa01 cogpa02 cogpa03 cogpa04 cogpa05 cogpa06
    cogpa07 cogpa08 roof01 roof02 roof03 roof04 roof05 roofcor1 buschase roofcor2
    amberly ambercor sch_hub schship labext ptcorr psycho ptexit labext l10start""",
    "l10start l10roids l10chasa l10chasb l10end slipjoin alta altdoc altdoc_b altdoc_c coreent corea",
    "corea coreb corec cored pretreas treasure afttreas throne labext"
]
SOURCES = [
    OUT / 'journey22/stderr.log',
    OUT / 'boilers4/verification/stderr.log',
    ROOT / 'analysis/campaign-final/homecoming-controller/dingodile-rockslide/err.log',
    OUT / 'island2/verification/stderr.log',
    ROOT / 'analysis/campaign-drive/ice-proof/dec-to-credits/err.log',
]

def itinerary():
    names = PATHS[0].split()
    for row in PATHS[1:]:
        new = row.split()
        if names[-1] != new[0]:
            raise ValueError('Falta uma ligação entre os trechos')
        names.extend(new[1:])
    return names

def ordered(chunks, required):
    found = []
    for tick, area in chunks:
        if len(found) == len(required):
            break
        if area.split('\\')[-1] == required[len(found)]:
            found.append([tick, area])
    return dict(visited=found, missing=required[len(found):])

def verify_segment(index, path):
    if path.is_file():
        log = path.read_text(encoding='utf8', errors='replace')
        checksum = sha256(path)
    else:
        analysis = ROOT / "analysis"
        with zipfile.ZipFile(analysis / "regressao-legado.zip") as archive:
            body = archive.read(path.relative_to(analysis).as_posix())
        checksum = hashlib.sha256(body).hexdigest()
        log = body.decode("utf-8", errors="replace").replace("\r\n","\n")
        del body
    chunks = [(int(t), area) for t, area in re.findall(
        r"\[probe\] @(\d+) chunk 0x[0-9A-Fa-f]+ '([^']+)'",log)]
    run = ordered(chunks, PATHS[index].split())
    checks = {
        'ordered': not run['missing'],
        'no_loss': loss_report(log)['no_loss'],
        'exit_ok': '--stop-at: exit 0' in log,
        'ntsc_u': 'region: NTSC-U SLUS-20909' in log,
        'traps_zero': 'site; 0 traps)' in log,
        'mods_zero': '[twinsanityevolved] mods=0:0:0' in log,
        'no_test_actions': '[te.test] b ' not in log,
    }
    if index == 0:
        checks['new_game'] = ': NewGame (10) <- MainMenu' in log and 'savestate: loaded ' not in log
    if index == len(PATHS)-1:
        from campaign_proof import final_events
        graphs = final_events(log)
        credits = re.search(r'game state @ boundary (\d+): Credits',log)
        phases = ['6511', '6055', '5561', '6507']
        checks['boss'] = all(key in graphs for key in phases) and all(
            graphs[a]['first'] < graphs[b]['first'] for a,b in zip(phases,phases[1:]))
        checks['credits_and_return'] = bool(credits and checks['boss'] and run['visited']
            and graphs['6507']['first'] < int(credits[1]) < run['visited'][-1][0])
    return dict(log=str(path.relative_to(ROOT)),sha256=checksum,
                checks=checks,ok=all(checks.values()),**run)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', action='store_true')
    opts=parser.parse_args()
    segments=[verify_segment(i, p) for i,p in enumerate(SOURCES)]
    for i,(a,b) in enumerate(zip(segments,segments[1:])):
        if a['ok'] and b['ok'] and a['visited'][-1][1] != b['visited'][0][1]:
            raise ValueError(f'Áreas distintas na junção {i}')
    report=dict(mode='overlap_independent_sessions',order=itinerary(),
        ok=all(s['ok'] for s in segments), segments=segments)
    if opts.report:
        (OUT/'segments.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print('Áreas distintas:',len(set(report['order'])), 'transições:',len(report['order'])-1)
    for segment in segments:
        print(segment['log'],len(segment['visited']),segment['missing'][:2],
              [k for k,v in segment['checks'].items() if not v])
    return int(not report['ok'])

if __name__=='__main__':
    raise SystemExit(main())
