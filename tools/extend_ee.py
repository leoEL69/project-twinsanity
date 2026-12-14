"""Execute com Python no diretório do projeto, após tools/ee_candidates.py."""
import json,os,shutil,subprocess
from pathlib import Path
from coverage_report import audit,write_table,totals
base=Path(__file__).resolve().parents[1]
root=base/'analysis'
out=root/'ee-reviewed'
out.mkdir(exist_ok=True)
ida=Path(os.getenv("IDAT",r"C:\Program Files\IDA Professional 9.2\idat.exe"))
db=out/'image.i64'
if not db.exists() or (out/'extension_error.log').exists():
    if (out/'extension_error.log').exists():
        (out/'extension_error.log').replace(out/'previous-error.log')
    shutil.copy2(root/'ee/image.i64',db)
    cmd=[str(ida),'-A','-L'+str(out/'ida.log'),'-S"'+str(base/'tools/ida_extend.py')+'"',str(db)]
    subprocess.run(cmd,cwd=base,env={**os.environ,'TW_OUT':str(out)},check=True,
                   creationflags=subprocess.CREATE_NO_WINDOW)
if not (out/'functions.tsv').exists():
    raise RuntimeError('Verifique a pasta ee-reviewed e o log antes de reiniciar a análise')
ee,gaps=audit(out,'EE')
rows=[ee]
for name,kind in [('disc','IRX'),('rom','ROM')]:
    for p in sorted((root/'modules'/name).glob('*/functions.tsv')):
        row,gap=audit(p.parent,kind)
        rows.append(row)
        gaps.extend(gap)
assert len(rows)==25
write_table(out/'coverage.tsv',list(ee),rows)
write_table(out/'gaps.tsv',list(gaps[0]),gaps)
stats={'ee':ee,'total':totals(rows)}
(out/'summary.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
print(stats)
