"""Compare vertex allocation churn, upload boundaries and replay output in the same executable."""
import argparse
import json
import re
from pathlib import Path

from campaign_start import sha256
from check_vertex_trace import read_events
from test_combat_render import run, SCENES
from test_remaster_stages import require


def read_counters(path):
    text = (path / 'game.log').read_text(encoding="latin1")
    rows = [tuple(map(int, m)) for m in re.findall(
        r"\[te.recycle\] builds (\d+) trims (\d+) freed (\d+) retained (\d+)", text)]
    require("render thread off" in text and "geometry builds: 2" in text and
            "prepared transforms: SSE2" in text, "Unexpected renderer settings")
    events, malformed = read_events(path / 'game.log')
    require(rows and events and not malformed and all(e[1] == "reuse" for e in events), str(path))
    require(not re.search(r"\b(?:refused|failed|missing) [1-9]\d*", text), "Invalid render counts")
    # These counters are draw commands, not skipped frames. The 16:9
    # deterministic chase already had rejected draws on the reference build.
    # Match every cumulative count, not just the final total.
    counts = r"\[te.gfx\] summary: presents (\d+) \(with draws (\d+)\).*?submitted (\d+), dropped (\d+)"
    version = path.parents[2].name
    previous = f"rc{int(version[2:]) - 1}"
    history = (path.parents[3] / previous / "pictures" / path.parent.name / previous / "game.log").read_text(encoding="latin1")
    draws = re.findall(counts, text)
    expected = re.findall(counts, history)
    if int(version[2:]) >= 23:
        # Retire textures only after synchronous playback has consumed them.
        expected = [(p, d, s, "0") for p, d, s, _ in expected]
    require(draws and draws == expected, f"Draw history diverged from {previous.upper()} or dropped draws")
    waits = re.findall(r"\[vertex-ring\].*? waited ([01])", text)
    require(len(events) == len(waits), "Missing vertex trace")
    return dict(frames=len(rows), dropped_draws=int(draws[-1][-1]), builds=sum(x[0] for x in rows), trims=sum(x[1] for x in rows),
                released=sum(x[2] for x in rows), max_reserved=max(x[3] for x in rows),
                switches=len(events), waits=waits.count('1'), sync_us=max(x[-1][0] for x in events))


def check(root, report):
    expected = json.loads((root / "final/pc-link.json").read_text())["sha256"]
    require(report["exe_sha256"] == expected, "Stale release")
    for scene in ("mecha", "chase"):
        runs = report["scenes"][scene]
        require(set(runs) == {"control", "recycle", "large"}, "Missing variants")
        source = root / "final" / SCENES[scene][0]
        seed = json.loads((source / "state.json").read_text())
        phase = seed["phases"][scene] if "phases" in seed else seed
        reference = json.loads((root / "pictures/report.json").read_text())["scenes"][scene]["runs"][root.name]
        baseline = None
        for name, entry in runs.items():
            path = root / "reuse" / scene / name
            text = (path / "game.log").read_text(encoding="latin1")
            probes = [s for s in text.splitlines() if s.startswith("[probe] @") and " pos " in s]
            images = {int(t): h for t, h in re.findall(r"^(\d+),(\w+)",
                      (path / "harness/frames.fhash").read_text(), re.M) if int(h, 16)}
            evidence = probes, images
            if baseline is None:
                baseline = evidence
            stats = read_counters(path)
            require({str(k): v for k, v in images.items()} == reference["hashes"], "Unexpected output")
            require(stats == entry and entry["frames"] >= phase["stop"]-phase["start"]-8, "Incomplete counters")
            require(f'({32 if name == "large" else 16} MiB)' in text and "vertex stream: dynamic" in text,
                    "Wrong buffer size or upload path")
            require(sha256(path / "pad") == seed["pad_sha256"] and len(probes) >= (phase["stop"]-phase["start"])//10
                    and set(images) == set(SCENES[scene][1]) and evidence == baseline, "Replay changed")
        a, b, c = (runs[n] for n in ("control", "recycle", "large"))
        require(a["builds"] == b["builds"] == c["builds"] and a["switches"] == b["switches"]
                and c["trims"] == b["trims"] and c["switches"] < b["switches"]
                and b["trims"] < a["trims"] and b["released"] < a["released"], "No reuse gain")
    return True


def measure(root):
    exe = sha256(root / "final/pacote/Crash Twinsanity.exe")
    report = {"exe_sha256": exe, "scenes": {}}
    for scene in ("mecha", "chase"):
        runs = report["scenes"][scene] = {}
        for mode in ("control", "recycle", "large"):
            options = dict(TE_VERTEX_RING="dynamic", TE_GFX_RECYCLE_STATS="1", TE_GFX_MESH_SIMD="1",
                           TE_GFX_RECYCLE="0" if mode == "control" else "1", TE_VERTEX_TRACE="1",
                           TE_GFX_BUILD_THREADS="2", TE_VERTEX_RING_16MB="0" if mode == "large" else "1")
            run(root / "final", mode, exe, scene, root / "reuse", root.name, False, diagnostics=options)
            runs[mode] = read_counters(root / "reuse" / scene / mode)
            print(scene, mode, runs[mode], flush=True)
    (root / "reuse/report.json").write_text(json.dumps(report, indent=2))
    check(root, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    measure(parser.parse_args().root.resolve())
