"""Inventário de vídeos e validação dos fluxos MPEG da ISO do usuário."""
import argparse,hashlib,json,subprocess,struct,sys
from pathlib import Path
from campaign_drive import ROOT,ISO

def iso_videos(f):
    def directory(lba,size):
        f.seek(lba*2048);raw=f.read(size);p=0
        while p+33<len(raw):
            n=raw[p]
            if not n:p=(p//2048+1)*2048;continue
            if n<34 or p+n>len(raw):raise ValueError('ISO directory')
            name=raw[p+33:p+33+raw[p+32]].decode('ascii').split(';')[0]
            if name not in ('\0','\x01'):yield name,*struct.unpack_from('<I4xI',raw,p+2),bool(raw[p+25]&2)
            p+=n
    f.seek(2048*16);pvd=f.read(2048)
    if pvd[:6]!=b'\x01CD001':raise ValueError('PVD')
    files=list(directory(*struct.unpack_from('<I4xI',pvd,158)))
    for key,lba,size,is_dir in files:
        if key=='FMV' and is_dir:
            for name,sector,length,sub in directory(lba,size):
                if sub:
                    for movie,start,span,nested in directory(sector,length):
                        if nested:raise ValueError('More folders in '+name)
                        yield name+'/'+movie,start,span
                else:yield name,sector,length

def inspect(f,probe,name,sector,size):
    from fractions import Fraction
    f.seek(sector*2048)
    data=f.read(size)
    assert len(data)==size
    pcm=[]
    for k in range(0,min(size,2**20),1<<20):
        pos=data.find(b'SShd',k,k+(1<<20))
        while pos>=0:
            if data[pos+32:pos+36]==b'SSbd' and pos>=4:
                fmt,sr,ch,interleave=struct.unpack_from('<4I',data,pos+8)
                length,=struct.unpack_from('<I',data,pos+36)
                pcm.append(dict(id=data[pos-4],format=fmt,rate=sr,channels=ch,block=interleave,bytes=length,
                       seconds=length/(2*ch*sr) if fmt==1 and ch*sr else None))
            pos=data.find(b'SShd',pos+4,k+(1<<20))
    a=subprocess.run([str(probe),'-v','error','-select_streams','v:0','-show_entries',
        'stream=codec_name,width,height,r_frame_rate,display_aspect_ratio,sample_aspect_ratio,field_order,nb_read_frames',
        '-count_frames','-of','json','-i','pipe:0'],input=data,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=75)
    video=json.loads(a.stdout)['streams'][0]
    video.pop('side_data_list',None)
    seconds=int(video['nb_read_frames'])/float(Fraction(video['r_frame_rate']))
    out=dict(name=name,size=size,sha256=hashlib.sha256(data).hexdigest(),sector=sector,seconds=seconds,video=video,
             pcm=pcm,diagnostics=a.stderr.decode(errors='replace')[:350],returncode=a.returncode)
    print(name,video['width'],video['height'],video.get('display_aspect_ratio'),video['nb_read_frames'],round(seconds,3),[round(i['seconds'] or 0,3) for i in pcm],out['diagnostics'][:70],flush=True)
    return out
if __name__=='__main__':
    probe=next((ROOT/'native/build-tools').rglob('ffprobe.exe'))
    with ISO.open('rb') as f:
        files=list(iso_videos(f))
        videos=[inspect(f,probe,*v) for v in files if v[0].upper().endswith('.PSS')]
    (ROOT/'analysis/fmv.json').write_text(json.dumps(dict(files=files,videos=videos),indent=2))

