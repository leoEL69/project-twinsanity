import os,collections,stat
from pathlib import Path
by=collections.defaultdict(lambda:[0,0])
def visit(path):
 for e in os.scandir(path):
  try:
   s=e.stat(follow_symlinks=False)
   if s.st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT:continue
   if e.is_dir(follow_symlinks=False):
    visit(e.path)
    continue
   p=Path(e.path)
   for k in ['total',p.parts[0],str(Path(*p.parts[:2])) if len(p.parts)>2 else 'files',p.suffix.lower(), ('qa'+p.suffix.lower() if p.parts[0]=='analysis' else 'rest')]:
    by[k][0]+=s.st_size;by[k][1]+=1
  except FileNotFoundError:pass
visit('.')
for k,(n,q) in sorted(by.items(), key=lambda x:-x[1][0])[:38]:
 print('%9.3f GiB'% (n/2**30),q,k)
