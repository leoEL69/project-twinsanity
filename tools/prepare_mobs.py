"""Prepare isolated enemy-heavy benchmarks using only the recorded New Game controls.

Each scene produces start.ps2st, stage.padlog, mc-SLUS-20909 and state.json
for bench_beach.py. Pass --env TE_CUTSCENE_STARTS=1 to bench_beach.py to
verify the replay later with --inspect game.log --scene ants (or chase).
"""
import argparse
from collections import Counter
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from campaign_start import ROOT, sha256


@dataclass(frozen=True)
class Scene:
    start: int
    stop: int
    area: str
    actor: str
    behavior: int
    events: dict


# Recorded in the English NTSC-U campaign from New Game. The ants spawn during
# the last part of a directed camera shot. Gameplay resumes at 49079, and the
# next cutscene begins at 50391. The first 120 samples are benchmark warmup.
SCENES = {
    "ants": Scene(48720, 50380, r"levels\earth\cavern\antfight", "DRONE_SOLDIER", 4133,
                  {48954: 3, 48989: 3, 49024: 3}),
    "chase": Scene(94200, 96000, r"levels\earth\totem\l03chase", "act_CHASE_TRIBESMAN17", 5857,
                   {94379: 2, 94566: 2, 94772: 2, 94826: 1, 95095: 4}),
}
PROBE = re.compile(r"^\[probe\] @(\d+) pos .*? dead (\d+) .*? gstate (\d+) chunk (\S+)")
EVENT = re.compile(r"^\[cs\.starts\] b (\d+): (\S+) (\S+) r0 runs (\d+) ")


def inspect(log, names):
    """Check the route and graph activations, not just the loaded room."""
    probes = {name: [] for name in names}
    events = {name: Counter() for name in names}
    with log.open(encoding="latin1") as lines:
        for line in lines:
            event = EVENT.match(line)
            probe = PROBE.match(line)
            if not (event or probe):
                continue
            at = int((event or probe)[1])
            for name in names:
                s = SCENES[name]
                if not s.start < at <= s.stop:
                    continue
                if event:
                    if (event[2].replace("\\\\", "\\") == s.area and event[3].split("|")[-1] == s.actor
                            and int(event[4]) == s.behavior):
                        events[name][at] += 1
                elif probe[2] != "0" or probe[4] != s.area:
                    raise ValueError(f"{name}: wrong room or death at {at} in {log}")
                elif probe[3] == "12":
                    probes[name].append(at)
    report = {}
    for name in names:
        s = SCENES[name]
        if events[name] != s.events:
            raise ValueError(f"{name}: expected {s.events}, observed {dict(events[name])} in {log}")
        playing = probes[name]
        if not playing or playing[-1] < s.stop - 10 or playing[0] > max(s.events) + 70:
            raise ValueError(f"{name}: missing playable part of the route in {log}")
        report[name] = dict(start=s.start, stop=s.stop, area=s.area, actor=s.actor,
                            behavior=s.behavior, events=dict(events[name]), activations=sum(events[name].values()),
                            playing_samples=len(playing), first_playing=playing[0], last_playing=playing[-1])
    return report


def prepare(exe, pad, out, names):
    exe = exe.resolve(strict=True)
    pad = pad.resolve(strict=True)
    out.mkdir(parents=True, exist_ok=False)
    for folder in ("mc", "mc-SLUS-20909", "mods"):
        (out / folder).mkdir()
    shutil.copyfile(pad, out / "campaign.padlog")
    stop = max(SCENES[name].stop for name in names) + 10
    cmd = [str(exe), "--config", "none", "--mc-dir", "mc", "--mods-dir", "mods",
           "--play-pad", "campaign.padlog", "--trace-player", "10", "--trace-state",
           "--text-language", "english", "--speech-language", "english", "--disc-speed", "console",
           "--deterministic", "--skip-movies", "--no-audio", "--no-kbm", "--no-sdl-input",
           "--stop-at", str(stop)]
    for name in names:
        (out / name).mkdir()
        cmd.extend(["--save-state", f"{name}/start.ps2st@{SCENES[name].start}"])
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_NO_DRAW="1", TE_CUTSCENE_STARTS="1", SDL_AUDIODRIVER="dummy")
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    log = out / "game.log"
    with log.open("wb") as output:
        subprocess.run(cmd, cwd=out, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=1800,
                       startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    text = log.read_text(encoding="latin1")
    if f"--stop-at {stop} reached" not in text:
        raise ValueError(f"Incomplete preparation in {log}")
    reports = inspect(log, names)
    exe_hash = sha256(exe)
    for name, data in reports.items():
        folder = out / name
        save = folder / "start.ps2st"
        if not save.is_file() or f"start.ps2st at boundary {data['start']} " not in text:
            raise ValueError(f"Missing state or incorrect boundary for {name} in {log}")
        shutil.copytree(out / "mc-SLUS-20909", folder / "mc-SLUS-20909")
        shutil.copyfile(out / "campaign.padlog", folder / "stage.padlog")
        data.update(save_sha256=sha256(save), exe_sha256=exe_hash, pad_sha256=sha256(folder / "stage.padlog"))
        (folder / "state.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(name, data["area"], data["start"], data["stop"], data["activations"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--padlog", type=Path, default=ROOT / "analysis/campaign-start/new-game.padlog")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--scene", choices=SCENES, action="append", help="Default: both scenes in one pass.")
    parser.add_argument("--inspect", type=Path, help="Read an existing game log without running the game.")
    args = parser.parse_args()
    names = list(dict.fromkeys(args.scene or SCENES))
    if args.inspect:
        print(json.dumps(inspect(args.inspect, names), indent=2))
    elif not args.exe or not args.out:
        parser.error("provide --exe and --out or use --inspect")
    else:
        prepare(args.exe, args.padlog, args.out, names)
