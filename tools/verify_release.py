"""Read-only checks of the installed PC game and its separate regression records."""
import argparse
import json
from pathlib import Path
from campaign_order import itinerary, ordered
from campaign_proof import verify
from campaign_start import ROOT, sha256

BASE = ROOT / "analysis"
RC = BASE / "rc04"
EXE = ROOT / "PC/Crash Twinsanity.exe"
PAD = BASE / "campaign-start/new-game.padlog"
PRACTICE = ROOT / "PC/userdata/treino/Praia.ps2st"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, default=RC / "campaign")
    parser.add_argument("--installation-only", action="store_true",
                        help="Skip the long replay report and do not assert story completion.")
    args = parser.parse_args()
    link = read(BASE / "pc-link.json")
    coverage = read(BASE / "us-coverage.json")
    camera = read(RC / "freecam/report.json")
    screen = read(RC / "screen/report-correct.json")
    graphics = read(RC / "visual/report.json")
    icons = read(RC / "icon/report.json")
    ship = read(RC / "softlock/result.json")
    boot = read(BASE / "package-04/portable-test/report.json")
    game_hash = sha256(EXE)
    code_hash = sha256(ROOT / "native/build-pc/TwinsanityRust.exe")
    practice_hash = sha256(PRACTICE)
    geometry = {k: len(screen[k]) for k in ("geometry_checks", "run_checks", "expected_checks")}
    tests = {
        "single_exe": list(EXE.parent.rglob("*.exe")) == [EXE],
        "package": link == read(RC / "pc-link.json") and game_hash == link["sha256"]
                   and EXE.stat().st_size == link["package"]["bytes"],
        "rust_module": link["game_functions"] == link["rust_definitions"]
                    == coverage["pc_module"]["rust"] == 8733 and link["rust_objects"] == 48,
        "static_analysis": coverage["ee"]["functions"] == coverage["ida"]["direct"] == 8692
                    and coverage["iop"]["functions"] == 2379 and coverage["ida"]["comments"] == 4205,
        "icon": link["package"]["icons"] == 8,
        "window_icons": icons["ok"] and icons["exe"] == game_hash and icons["exit"] == 0
                        and set(icons["resource"]) == {"small", "large"}
                        and icons["window"] == icons["resource"],
        "standalone": all(all(boot[k].values()) for k in ("beach", "boot")),
        "practice": practice_hash == camera["meta"]["save_sha256"] == screen["meta"]["save_sha256"],
        "camera": camera["ok"] and camera["meta"]["exe_sha256"] == game_hash
                    and camera["runs"]["default"]["ok"],
        "screen": screen["matches_expectation"] and screen["meta"]["exe_sha256"] == game_hash
                    and screen["captures_ok"] and all(all(screen[k].values()) for k in geometry),
        "graphics": graphics["exe"] == code_hash and len(graphics["runs"]) == 4
                    and all(r["exit"] == 0 and all(r["checks"].values()) for r in graphics["runs"].values()),
        "high_seas": ship["ok"] and ship["build"]["sha256"] == code_hash
                    and all(ship[k]["ok"] and ship[k]["playing"] for k in ("stall", "one-tick", "pass")),
    }
    result = dict(exe=game_hash, checks=tests, screen=geometry, campaign_checked=False)
    if not args.installation_only:
        folder = args.campaign.resolve()
        meta = read(folder / "report.json")
        trace = verify(folder, 518300, "return", PAD)
        path = ordered(trace["chunks"], itinerary())
        tests["campaign"] = (meta["ok"] and meta["embedded"] and meta["exe_sha256"] == game_hash
                             and meta["source_sha256"] == sha256(PAD) and trace["ok"]
                             and trace["player_blocks_sha256"] == meta["player_blocks_sha256"]
                             and trace["milestones"] == meta["milestones"] and not path["missing"])
        # The short names in the historical itinerary repeat across both dimensions.
        locations = [name for _, name in trace["chunks"] if name.startswith("levels\\")]
        portal = [r"levels\ice\hub\psycho", r"levels\altearth\lab\psycho",
                  r"levels\altearth\lab\ptexit", r"levels\altearth\lab\labext"]
        tests["portal"] = any(locations[i:i+len(portal)] == portal for i in range(len(locations)))
        result.update(campaign_checked=True, milestones=trace["milestones"],
                      full_paths=len(set(locations)), observed_transitions=len(locations) - 1,
                      transitions=len(path["visited"]) - 1, areas=len(set(itinerary())),
                      samples=trace["samples"], lives=trace["lives"][-1][1],
                      loss=not trace["survival"]["no_loss"], loads=trace["state_loads"])
    result["ok"] = all(tests.values())
    print(json.dumps(result, indent=2))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
