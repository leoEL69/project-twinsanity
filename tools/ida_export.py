"""Execute com IDAPython em idat -A -S... pelo lote run_ida.py."""
import sys, os, traceback, json, csv, hashlib, time
from pathlib import Path
import ida_auto, ida_bytes, ida_funcs, ida_name, ida_ida, ida_kernwin, ida_nalt
import ida_loader, ida_pro, ida_segment, ida_lines, ida_hexrays as hx, idautils, ida_xref
root = Path(os.environ["TW_OUT"])
root.mkdir(parents=True, exist_ok=True)
def progress(s):
    with (root / "status.log").open("a",encoding="utf-8") as fp:
        print(time.strftime("%H:%M:%S"), s, file=fp)
def tsv(name):
    fp=(root/name).open('w',encoding='utf-8',newline='')
    return fp,csv.writer(fp,delimiter='\t',lineterminator='\n')
def run():
    progress("waiting for autoanalysis")
    ida_auto.auto_wait()
    meta=dict(processor=ida_ida.inf_get_procname(),input=ida_nalt.get_root_filename(),
              sha256=ida_nalt.retrieve_input_file_sha256().hex(), segments=[
    (ida_segment.get_segm_name(ida_segment.getseg(e)), f"{e:08X}",f"{ida_segment.getseg(e).end_ea:08X}")
    for e in idautils.Segments()])
    have=hx.init_hexrays_plugin()
    if not have:
        ida_loader.load_and_run_plugin("hexmips",0)
        have=hx.init_hexrays_plugin()
    meta['hexrays']=hx.get_hexrays_version() if have else None
    addrs=list(idautils.Functions())
    meta['functions']=len(addrs)
    progress(str(meta))
    (root/'meta.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    fs,ws=tsv('strings.tsv')
    ws.writerow(['address','string','refs'])
    for s in idautils.Strings():
        ws.writerow([f'{s.ea:08X}',str(s).replace('\n',r'\n').replace('\r',r'\r'),','.join(f'{e:08X}' for e in idautils.DataRefsTo(s.ea))])
    fs.close()
    ff,wf=tsv('functions.tsv')
    fx,wx=tsv('calls.tsv')
    wf.writerow(['address','end_exclusive','size','name','chunks','result','reason','file','line'])
    wx.writerow(['caller','site','target'])
    out=root/'pseudo'
    out.mkdir(exist_ok=True)
    err=0; group=None; fp=None; line=1
    for n,ea in enumerate(addrs):
        if n%250==0:
            progress(f'{n}/{len(addrs)}, failed {err}')
            ff.flush()
        f=ida_funcs.get_func(ea)
        name=ida_funcs.get_func_name(ea)
        chunks=list(idautils.Chunks(ea))
        for ref in idautils.XrefsTo(ea,ida_xref.XREF_FAR):
            if ref.type in (ida_xref.fl_CN,ida_xref.fl_CF):
                caller=ida_funcs.get_func(ref.frm)
                wx.writerow([f'{caller.start_ea:08X}' if caller else '',f'{ref.frm:08X}',f'{ea:08X}'])
        g=f"{ea>>12:05X}000.c"
        if g!=group:
            if fp: fp.close()
            group=g; fp=(out/g).open('w',encoding='utf-8'); line=1
        reason=''; ok=False; body=''
        try:
            if have:
                fail=hx.hexrays_failure_t()
                cf=hx.decompile(ea,fail,hx.DECOMP_NO_CACHE)
                if cf:
                    body='\n'.join(ida_lines.tag_remove(l.line) for l in cf.get_pseudocode())
                    ok=bool(body)
                else: reason=f"{fail.errea:X}: {fail.desc()}"
                cf=None
            else: reason='Hex-Rays unavailable'
        except Exception as ex: reason=str(ex)
        if not ok:
            err+=1
            body=f'/* {reason} */\n'+'\n'.join(f'// {e:08X}  '+ida_lines.tag_remove(ida_lines.generate_disasm_line(e,0) or '') for e in idautils.FuncItems(ea))
        text=f'// {ea:08X}  {name}\n{body}\n\n'
        fp.write(text)
        wf.writerow([f'{ea:08X}',f'{f.end_ea:08X}',sum(b-a for a,b in chunks),name,
                     ','.join(f'{a:08X}-{b:08X}' for a,b in chunks),'pseudo' if ok else 'asm',reason,group,line])
        line+=text.count('\n')
        if n%500==499 and have: hx.clear_cached_cfuncs()
    if fp: fp.close()
    ff.close();fx.close()
    meta.update(pseudocode=len(addrs)-err,asm_fallback=err)
    (root/'meta.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    progress("done "+str(meta))
try:
    run()
except BaseException:
    progress(traceback.format_exc())
    ida_pro.qexit(1)
ida_pro.qexit(0)
