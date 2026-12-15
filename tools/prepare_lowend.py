"""Build fresh chapter states for timed low-end tests, using only the practice menu."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from campaign_start import sha256
from test_remaster_stages import require

# The game saves differ between builds. Keep the pad events identical.
STAGES = {
    "gear": ("engrenagem", 2770, 3800, r"levels\ice\iceclimb\bergint"),
    "school": ("school/corredor_lado/normal", 2870, 3460, r"levels\school\rooftop\roofcor2"),
}


def prepare(exe, routes, base, name):
    source, start, stop, area = STAGES[name]
    out = base / name
    for d in ("mc", "mods", "mc-SLUS-20909"):
        (out / d).mkdir(parents=True)
    (out/"mc-SLUS-20909/campaign.clear").write_text("Twinsanity 24\n", encoding="ascii")
    shutil.copyfile(routes/source/"stage.padlog", out/"stage.padlog")
    (out/"settings.ini").write_text("video.scale = 1\nvideo.texture_scale = 1x\nvideo.aspect = 4:3\n"
                                    "video.vsync = off\nvideo.frame_rate = 60\n", encoding="ascii")
    cmd = [str(exe.resolve()), "--config", "settings.ini", "--mc-dir", "mc", "--mods-dir", "mods",
           "--play-pad", "stage.padlog", "--trace-player", "10", "--disc-speed", "console",
           "--text-language", "portuguese", "--speech-language", "english", "--no-kbm", "--no-sdl-input",
           "--skip-movies", "--no-audio", "--deterministic", "--save-state", f"start.ps2st@{start}",
           "--stop-at", str(start + 10)]
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_CAMERA_REMASTER="1", SDL_AUDIODRIVER="dummy")
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    with (out/"game.log").open("wb") as log:
        subprocess.run(cmd, cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180,
                       startupinfo=si, creationflags=subprocess.CREATE_NO_WINDOW, env=env)
    text = (out/"game.log").read_text(encoding="latin1")
    require(area in text and (out/"start.ps2st").is_file() and f"--stop-at {start+10} reached" in text,
            f"Fase inesperada em {name}")
    data = dict(exe_sha256=sha256(exe), pad_sha256=sha256(out/"stage.padlog"),
                save_sha256=sha256(out/"start.ps2st"), start=start, stop=stop, area=area)
    (out/"state.json").write_text(json.dumps(data, indent=2))
    print(name, area, start, stop, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", required=True, type=Path)
    p.add_argument("--routes", type=Path, default=Path("analysis/rc17"))
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    for stage in STAGES:
        prepare(args.exe, args.routes, args.out, stage)
