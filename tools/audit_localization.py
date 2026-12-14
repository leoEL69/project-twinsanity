"""Confere os arquivos de texto, a fonte original e os vídeos originais antes de qualquer intervenção."""
import sys,json,hashlib,csv
from pathlib import Path
from collections import Counter
from campaign_drive import ROOT
sys.path.insert(0,str(ROOT/'native/tools/font'))
from psf import read_psf

def audit():
    with (ROOT/'analysis/archive.tsv').open(encoding='utf-8-sig') as f:
        index=list(csv.DictReader(f,delimiter='\t'))
    text={}
    with (ROOT/'original/CRASH6/CRASH.BD').open('rb') as bd:
        for item in index:
            key=item['nome']
            if not key.lower().endswith(('.txt','.psf')):continue
            bd.seek(int(item['offset']));buf=bd.read(int(item['bytes']))
            assert len(buf)==int(item['bytes'])
            if key==r'Startup\Fonts\Crash.psf':
                font=read_psf(buf)
                font_sha=hashlib.sha256(buf).hexdigest()
            if key.lower().endswith('.txt'):
                text[key]=dict(sha256=hashlib.sha256(buf).hexdigest(),lines=len(buf.splitlines()),bytes=len(buf))
    letters='áàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ'
    direct={chr(font['first']+k) for k,g in enumerate(font['glyphs']) if g['page'] and g['w']>0 and g['h']>0}
    videos=json.loads((ROOT/'analysis/fmv.json').read_text())['videos']
    if not videos or not all(i['returncode']==0 and not i['diagnostics'] and int(i['video']['nb_read_frames'])>0 for i in videos):
        raise RuntimeError('Revisar diagnósticos dos vídeos')
    return dict(text=text, font=dict(pages=len(font['pages']),first=font['first'],slots=len(font['glyphs']),
               missing_direct_latin1=''.join(c for c in letters if c not in direct),sha256=font_sha),
               fmv=dict(files=len(videos),frames=sum(int(i['video']['nb_read_frames']) for i in videos),
               aspects=Counter(i['video']['display_aspect_ratio'] for i in videos),
               audio_tail_ms={i['name']:round(1000*(i['pcm'][0]['seconds']-i['seconds'])) for i in videos if i['pcm'] and i['pcm'][0]['seconds'] and abs(i['pcm'][0]['seconds']-i['seconds'])>.05}))
if __name__=='__main__':
    report=audit()
    (ROOT/'analysis/preflight.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print(report['font'],report['fmv'],len(report['text']))
