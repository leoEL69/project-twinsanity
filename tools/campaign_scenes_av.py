"""Audit the five 3D scenes advanced by the long recording and a voice restore.

Only reads isolated test runs. The five branches replay the original controls
until Watching, then hold a neutral pad through the natural return to Playing.
The voice check compares two sessions of the corrected binary, one from the
title and one loaded before Cortex starts speaking.
"""
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from campaign_movies import BASE, check, movement, pictures, probes, remap, schedule
from campaign_start import read_pad, sha256


@dataclass(frozen=True)
class Scene:
    folder: str
    actor: str
    state: int
    watch: int
    resume: int
    stop: int
    captions: int


SCENES = (
    Scene("praia1", "BEACH_TRAINING_CUTSCENE_DIRECTOR1", 2668, 3138, 3591, 3690, 0),
    Scene("boss2", "CORTEX_TRAINING_MINIBOSS", 0, 21750, 24011, 24090, 11),
    Scene("party2", "PARTY_ARENA_DIRECTOR", 33630, 34386, 35539, 35640, 1),
    Scene("escape1", "CORTEX_FOLLOW_MANAGER", 60630, 61408, 61792, 62030, 0),
    Scene("slide2", "SLIPSLIDE_CUTSCENE_DIRECTOR", 173804, 174341, 176256, 176400, 5),
)
TITLE = Scene("vozcontinua", SCENES[1].actor, 0, 21750, 24011, 24090, 11)
RESTORE = Scene("vozc", SCENES[1].actor, 18030, 18380, 20641, 20720, 11)
VOICE = r"stream=4 voice=6 file=7 offset=9717760 bytes=671424 header=48 rate=32000 "


def scene_pcm(folder, scene):
    pcm = np.memmap(folder / "mix.f32", mode="r", dtype="<f4").reshape(-1, 2)
    check(len(pcm) == (scene.stop - scene.state) * 800, f"Wrong audio length in {folder}")
    return pcm[(scene.watch - scene.state) * 800:(scene.resume - scene.state) * 800]


def verify_scene(args, scene, pad, movies, reference):
    folder = args.inspect / scene.folder
    log = folder / "stderr.log"
    text = log.read_text(encoding="utf8", errors="replace")
    check((folder / "exit.txt").read_text().strip() == "0", f"Nonzero return from {folder}")
    check("-> text portuguese by name" in text and "speech english by name" in text,
          f"Unexpected languages in {folder}")
    check("action=fail" not in text and "not re-read after load" not in text, f"Missing sound in {folder}")
    check("level_select=off speedrun=off infinite_lives=off" in text, f"Gameplay override in {folder}")
    if scene.state:
        check(f"at{scene.state}.ps2st (boundary {scene.state}," in text and "[te.qa] movie replay:" not in text,
              f"Wrong restored state in {folder}")
        expected = {t: v for t, v in pad.items() if t <= scene.watch}
    else:
        check("savestate: loaded" not in text and "[te.qa] movie replay: full playback" in text,
              f"Expected a full title run in {folder}")
        expected = {remap(t, movies): v for t, v in pad.items() if t <= scene.watch and remap(t, movies) <= scene.watch}
    expected[scene.watch + 1] = "0000 128 128 128 128"
    check(read_pad(folder / "campaign.padlog") == expected, f"Wrong approach or extra input in {folder}")
    events = text.partition(f"game state @ boundary {scene.watch}: Watching (13) <- Playing (12)")[2]
    check(events and "[te.cutscene] skipped" not in events and "Restarting (" not in events
          and f"game state @ boundary {scene.resume}: Playing (12) <- StartingPlay (11)" in events,
          f"No natural return in {folder}")
    watched = re.findall(r"^\[te.cutscene\] watched, (.+)$", events, re.M)
    check(len(watched) == 1 and "act_" + scene.actor in watched[0], f"Wrong scene in {folder}")
    cues = re.findall(r"^\[caption\] (\d+) ms (.+)$", events, re.M)
    lines = [c for c in cues if c[1] != "off"]
    check(len(lines) == scene.captions and (not lines or cues[-1][1] == "off"), f"Wrong caption count in {folder}")
    if scene.actor == TITLE.actor:
        for event in ("start", "end"):
            check(re.search(r"^\[audio.stream\] action=" + event + " .+ " + VOICE, text, re.M),
                  f"Cortex voice did not {event} in {folder}")

    if not scene.state:
        trace = movement(args.reference, log, movies, scene.watch)
        check(not trace["differences"] and trace["last"] == scene.watch, f"Title approach changed in {folder}")
    last = scene.state if scene.state else remap(1280, movies) - 1
    digest = hashlib.sha256()
    for tick, value in probes(log):
        check(tick == last + 1, f"Missing sample in {folder} at {tick}")
        last = tick
        if scene.state and tick <= scene.watch:
            check(value == reference[tick], f"Approach changed in {folder} at {tick}")
        if tick >= scene.watch:
            state = 13 if tick < scene.resume - 2 else 11 if tick < scene.resume else 12
            check(f" gstate {state} ".encode() in value and b" dead 0 " in value,
                  f"Unexpected activity in {folder} at {tick}")
            digest.update(value + b"\n")
    check(last == scene.stop, f"Truncated recording in {folder}")
    pcm = scene_pcm(folder, scene)
    rms = np.sqrt(np.mean(pcm.astype("float64") ** 2, axis=0))
    check(np.isfinite(pcm).all() and np.max(np.abs(pcm)) <= 1 and np.min(rms) > 0,
          f"Invalid stereo sound in {folder}")
    keys = list(range(scene.watch + 10, scene.stop, 100))
    images = pictures(folder, [dict(name=scene.folder, keys=keys)])[scene.folder]
    return dict(actor=scene.actor, state=scene.state, watch=scene.watch, resume=scene.resume, stop=scene.stop,
                captions=lines, images=images, images_in_scene=sum(t < scene.resume for t in keys),
                stereo_frames=len(pcm), rms=rms.tolist(), pcm_sha256=hashlib.sha256(pcm).hexdigest(),
                pose_sha256=digest.hexdigest(), pad_sha256=sha256(folder / "campaign.padlog"),
                configuration_sha256=sha256(folder / "video.ini"), log_sha256=sha256(log))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inspect", type=Path, default=BASE / "rc07/filmes")
    parser.add_argument("--reference", type=Path, default=BASE / "rc06b/campanha-pt/stderr.log")
    parser.add_argument("--pad", type=Path, default=BASE / "campaign-start/new-game.padlog")
    parser.add_argument("--catalog", type=Path, default=BASE / "fmv.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    pad = read_pad(args.pad)
    movies = schedule(args.reference, args.catalog)
    spans = [(s.state, s.watch) for s in (*SCENES, RESTORE) if s.state]
    reference = {}
    for tick, value in probes(args.reference):
        if tick > max(b for _, b in spans):
            break
        if any(a < tick <= b for a, b in spans):
            reference[tick] = value
    records = {s.folder: verify_scene(args, s, pad, movies, reference) for s in (*SCENES, TITLE, RESTORE)}
    title, loaded = records[TITLE.folder], records[RESTORE.folder]
    for key in ("captions", "pose_sha256", "configuration_sha256", "pcm_sha256"):
        check(title[key] == loaded[key], f"Restoration changed {key}")
    check(list(title["images"].values()) == list(loaded["images"].values()), "Restoration changed the image")
    check(records["boss2"]["pcm_sha256"] == title["pcm_sha256"], "Original uninterrupted audio changed")
    result = dict(scenes={s.folder: records[s.folder] for s in SCENES},
                  restore=dict(title=title, loaded=loaded, identical_stereo_frames=title["stereo_frames"],
                               identical_images=len(title["images"])))
    with args.out.open("x", encoding="utf8") as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
        out.write("\n")
    print("scenes", len(SCENES), "stereo frames", title["stereo_frames"], "matched pictures", len(title["images"]))


if __name__ == "__main__":
    main()
