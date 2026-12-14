"""Confere as duas execuções completas de High Seas e a variação de um ciclo."""
import hashlib
import json
import re
from pathlib import Path
from campaign_start import OUT, read_pad, sha256

ROOT = OUT / "softlock"
def require(ok, why):
    if not ok:
        raise ValueError(why)

def controls(source):
    changes = read_pad(source/"campaign.padlog")
    state = None
    for tick in range(1,195001):
        if tick in changes:
            state = changes[tick].split("#")[0].strip()
        yield state

def digest(source, end):
    h = hashlib.sha256()
    count = 0
    last = None
    with (source/"stderr.log").open("rb") as file:
        for line in file:
            if not line.startswith(b"[probe] @") or b" pos (" not in line:
                continue
            tick = int(line.split()[1][1:])
            if tick > end:
                break
            require(not last or tick>last, f"ordem de ciclos em {source}")
            last = tick
            h.update(line)
            count += 1
    require(last==end and count>180000 and (source/"exit.txt").read_text().strip()=="0", str(source))
    return {"sha256":h.hexdigest(),"samples":count,"last":last}

def main():
    triple = json.loads((ROOT/"triple-1/result.json").read_text())
    records = {}
    for name, expected in {"stall":None,"pass":190679,"one-tick":190600}.items():
        record=triple[name]
        require(record["playing"]==expected and record["exited"] and not record["deaths"],name)
        require(record["pad_sha256"]==sha256(ROOT/name/"campaign.padlog"),name)
        records[name]={k:record[k] for k in ["watching","playing","duration","pad_sha256"]}
    delta = [(i,a,b) for i,(a,b) in enumerate(zip(controls(ROOT/"stall"),controls(ROOT/"one-tick")),1) if a!=b]
    require(delta==[(187758,"0000 128 128 128 128","0000 0 128 128 128")],str(delta[:2]))
    pairs={}
    for label,end,rust in [("pass",190801,OUT/"journey21"),("stall",195000,ROOT/"stall-rust-cold/stall")]:
        cpp=ROOT/(label+"-cpp-cold")/label
        for path in (cpp,rust):
            require(list(controls(ROOT/label))[:end]==list(controls(path))[:end],str(path))
        a,b=digest(rust,end),digest(cpp,end)
        require(a==b,f"traço {label}")
        pairs[label]={**a,"rust":str(rust.relative_to(OUT)),"cpp":str(cpp.relative_to(OUT))}
    report={"controls":records,"single_difference":delta,"matching_cold_runs":pairs}
    (ROOT/"comparison.json").write_text(json.dumps(report,indent=2)+"\n")
    print("High Seas",[(k,v["samples"]) for k,v in pairs.items()],delta[0][0])

if __name__=="__main__":
    main()

