"""Confere a RC17 com a câmera original, o percurso da praia e a captura em tempo real."""
import argparse
import json

from verify_rc16 import verify_common
from verify_release import BASE, read, sha256

RC = BASE / "rc17"


def verify(installation_only=False, staged=False):
    audit = verify_common("rc17", installation_only, staged)
    if installation_only:
        return audit

    verify_camera(audit, RC)
    checks = audit["checks"]
    checks["visibilidade"] = all("288000 exact matches" in (RC / f"box/report_{mode}.txt").read_text()
                                   for mode in (0, 1))
    checks["cadencia"] = (RC / "units.log").read_text().strip().endswith("OK")
    return verify_capture(audit)


def verify_camera(audit, package):
    from test_camera_log import KEYS, VARIANTS, compare_trace
    checks = audit["checks"]
    build = audit["exe"]
    checks["posicao"] = audit["identical_replay"] and all(
        x["equal"] and x["max_position_error"] == 0 for x in audit["simulation"].values())
    # Compare with both the earlier unmodified rig and this very build with
    # the extra view disabled. Preserve the old remaster differences separately.
    original = read(BASE / "rc16/beach/reference/report.json")["exe_sha256"]
    historical = {}
    for name in ("", *VARIANTS):
        keys = VARIANTS[name][0] if name else KEYS
        before = RC / "classic" / name
        off, on = (package / d / name for d in ("rig", "tronco"))
        a, b, c = (read(d / "report.json") for d in (before, off, on))
        match = compare_trace(on, off, keys)
        checks["camera_" + (name or "principal")] = (
            a["exe_sha256"] == original and b["exe_sha256"] == c["exe_sha256"] == build
            and not a["remaster"] and not b["remaster"]
            and a["pad_sha256"] == b["pad_sha256"] == c["pad_sha256"] == sha256(on / "run.padlog")
            and compare_trace(on, before, keys)["equal"] and match["equal"]
            and match["first_camera_change"] is None)
        historical[name or "main"] = compare_trace(on, BASE / "rc16/beach/reference" / name, keys)
    audit["vs_rc15_remaster"] = historical


def verify_capture(audit):
    checks = audit["checks"]
    build = audit["exe"]
    old, new = (read(RC / d / "report.json") for d in ("capture16", "capture"))
    checks["captura"] = (new["exe_sha256"] == build
        and old["exe_sha256"] == read(BASE / "rc16/final/pc-link.json")["sha256"]
        and all(old[k] == new[k] for k in ("pad_sha256", "config_sha256", "rate", "stop", "frames", "end"))
        and all(r["encoder"]["source"] == "game_ppm" and r["encoder"]["frames"] == 1640
                and r["rate"] == 60 and r["frames"] == 1510 for r in (old, new))
        and abs(new["swap_fps"] - 60) < .1 and new["swap_interval_ms"]["p99"] < 20)
    audit["captura"] = {k: new[k] for k in ("swap_fps", "swap_interval_ms", "swap_over_25_ms",
                                             "finish_past_next_tick", "encoder")}
    high = read(RC / "stress/report.json")
    checks["captura_1080p"] = (
        all(high[k] == new[k] for k in ("exe_sha256", "pad_sha256", "config_sha256", "rate", "stop", "frames", "end"))
        and new["encoder"]["output"] == "1280x720" and high["encoder"]["output"] == "1920x1080"
        and high["encoder"]["frames"] == 1640 and high["encoder"]["source"] == "game_ppm"
        and abs(high["swap_fps"] - 60) < .1 and high["swap_interval_ms"]["p99"] < 20)
    audit["captura_1080p"] = {k: high[k] for k in audit["captura"]}
    audit["ok"] = all(checks.values())
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true")
    result = verify(staged=parser.parse_args().staged)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(not result["ok"]))
