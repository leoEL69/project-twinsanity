"""Check or replay the chapter-local, controller-only Iceberg Lab and Ant Agony routes."""
import argparse
import hashlib
import json
from pathlib import Path
from campaign_drive import QA, drive, readpad
from campaign_loss import loss_report

HOME = QA / "ice-proof"
ROUTES = {
    "iceclimb": ("ice_iceclimb_caveent",4460,["caveent","bergint"],[]),
    "uka-to-lab": ("ice_iceclimb_ukafight",17550,["ukafight","ukatrans","labext"],
                   [(4043,5451,"act_BOILER_GLASS_PANEL2"),
                    (7721,1911,"act_CORTEX"),(9423,1911,"act_CORTEX"),(11092,1911,"act_CORTEX"),
                    (11493,5697,"act_UKA_ICE_MONSTER")]),
    "slide-to-highseas": ("ice_slipslide_l05start",19900,["l05start","l05roids","l05chasa","l05chasb","l05river","l05grind","l05brawl","gpa01"],
              [(3222,5549,"act_CRASH"),(9133,6093,"act_CRASH"),(13038,6093,"act_CRASH"),
               (18538,6257,"act_CRASH")]),
    "highseas-to-lab": ("ice_highseas_gpa01",42600,[f"gpa{i:02}" for i in range(1,13)]+["labext"],
                        [(6764,4549,"act_CRASH"),(8397,2751,"act_CRASH"),
                         (9072,4791,"act_CRASH"),(9353,4791,"act_CRASH"),
                         (10671,4419,"act_CRASH"),(11120,4419,"act_CRASH"),(16701,4791,"act_CRASH"),
                         (17845,5197,"act_CRASH"),(20018,2991,"act_NGIN"),(21579,2991,"act_NGIN"),
                         (23187,2991,"act_NGIN"),(23461,6799,"act_NGIN"),(23970,6021,"act_CRASH"),
                         (27001,1055,"act_CRASH"),(27079,2453,"act_CRASH"),(29661,1055,"act_CRASH"),
                         (29735,5783,"act_CRASH"),(30835,5971,"act_N_BRIO_MAN"),(30835,5969,"act_N_TROPY"),
                         (32588,4515,"act_HENCHMANIA_BOSSFIGHT_DIRECTOR"),
                         (33442,4539,"act_HENCHMANIA_BOSSFIGHT_DIRECTOR"),
                         (34854,4515,"act_HENCHMANIA_BOSSFIGHT_DIRECTOR"),
                         (35707,4539,"act_HENCHMANIA_BOSSFIGHT_DIRECTOR"),
                         (37023,4515,"act_HENCHMANIA_BOSSFIGHT_DIRECTOR"),
                         (37876,4539,"act_HENCHMANIA_BOSSFIGHT_DIRECTOR"),
                         (39186,6719,"act_CRASH"),(39186,4523,"act_HENCHMANIA_BOSSFIGHT_DIRECTOR"),
                         (39278,4993,"act_N_BRIO_MONSTER"),(39529,1193,"act_CRASH")]),
}


ROUTES["uka-to-slide"] = (
    "ice_iceclimb_ukafight",32930,
    ["ukafight","ukatrans","labext","labint","labext","ptcorr","psycho","ptexit","labext","slipent","l05start"],
    ROUTES["uka-to-lab"][3] + [
        (19216,5375,"act_CRASH"),(19301,1833,"act_GENERIC_FMV_PLAYER1"),
        (20098,1833,"act_COUNTER_RELAY2"),(20577,1833,"act_COUNTER_RELAY2"),
        (21043,5375,"act_COUNTER_RELAY2"),(21128,6237,"act_GENERIC_FMV_PLAYER1"),
        (25180,5385,"act_CRASH"),(31660,4791,"act_CRASH"),(32434,4791,"act_CRASH")],
)


ROUTES["uka-to-highseas"] = (
    "ice_iceclimb_ukafight",49600,ROUTES["uka-to-slide"][2] + ROUTES["slide-to-highseas"][2][1:],
    ROUTES["uka-to-slide"][3] + [
        (33059,5549,"act_CRASH"),(38486,6093,"act_CRASH"),
        (42383,6093,"act_CRASH"),(48122,6257,"act_CRASH")],
)


ROUTES["lab-to-boiler"] = (
    r"levels\ice\hub\labext",16900,["labext","airship","sch_hub","slk01","boiler_1"],
    [(3971,5495,"act_CRASH"),(9455,6765,"act_CRASH"),(10394,1833,"act_TIMER_RELAY8"),
     (10661,1833,"act_COUNTER_RELAY2"),(11019,1833,"act_COUNTER_RELAY2"),
     *[(b,4169,"CORTEXLASER") for b in (10558,10617,10846,10906,10965,11252,11523)],
     (11620,5259,"act_HUB2_TO_HUB3_CUTSCENE_DIRECTOR"),(12180,5605,"act_CRASH")],
)
ROUTES["ant-agony"] = (
    r"levels\altearth\core\corea", 55000,
    ["corea", "coreb", "corec", "cored", "pretreas", "treasure", "afttreas", "throne"],
    [*[(b,5447,"act_TWINTECH_BALL_DOCK1") for b in (3590,6342,16430,43999,47319,49375)],
     *[(b,1055,"act_CRASH1") for b in (4670,7145,12049,17152,19366,21943,24417,30339,
                                       30740,34903,37352,39245,41533,43843,52912)],
     *[(b,5425,"act_CRASH1") for b in (7264,7313,7362,7698,7869,7957,22350,22725,
                                       23174,23648,36386,36572,36769,37165)],
     *[(b,5221,"act_CRASH1") for b in (14853,29586,32298,38730)],
     *[(b,5851,"act_ALTEARTH_DOCAMOK_PRESSURE_PAD") for b in (14856,29589)],
     (6851,4791,"act_CRASH1"),(11414,4167,"act_CRASH1"),(43292,4167,"act_CRASH1"),
     (43524,5197,"act_CRASH1"),(44747,4791,"act_CRASH1"),(45256,57,"NITROCRATE"),
     (47502,3395,"act_TWINTECH_BALL_DOCK1"),(49558,3395,"act_TWINTECH_BALL_DOCK1"),
     (50436,6327,"act_CRASH1"),(53380,5721,"-")],
)
ROUTES["ant-agony-to-credits"] = (
    ROUTES["ant-agony"][0],79220,ROUTES["ant-agony"][2]+["labext"],
    ROUTES["ant-agony"][3]+[
        *[(b,5813,"NINAHAND") for b in (56953,58101,59278)],
        *[(b,5813,"act_NINA") for b in (57112,58262,59437)],
        (60445,6055,"CORTEXLASER"),(62501,6055,"CORTEXLASER"),
        (63407,5561,"-"),(63841,5561,"-"),
    ],
)
ROUTES["dec-to-core"] = (
    "dec",37500,["corea","coreb","corec"],
    [*[(b,5447,"act_TWINTECH_BALL_DOCK6") for b in (21135,23943,34013)],
     (22208,1055,"TWINTECH_BOMB"),(22514,5221,"act_CRASH1"),
     *[(b,1055,"act_CRASH1") for b in (24749,29653,34756,36964)],
     *[(b,5425,"act_CRASH1") for b in (24868,24917,24966,25302,25392,25564)],
     (32395,5221,"act_CRASH1")],
)
ROUTES["dec-to-vault"] = (
    "dec",62000,ROUTES["dec-to-core"][2]+["cored","pretreas"],
    ROUTES["dec-to-core"][3]+[
        *[(b,1055,"act_CRASH1") for b in (39541,42011,47933,48334,52502,54951,56839,59127,61437)],
        *[(b,5221,"act_CRASH1") for b in (47180,49891,56324)],
        (61118,5197,"act_CRASH1"),(61594,5447,"act_TWINTECH_BALL_DOCK6"),
    ],
)
ROUTES["dec-to-throne"] = (
    "dec",72120,ROUTES["dec-to-vault"][2]+["treasure","afttreas","throne"],
    ROUTES["dec-to-vault"][3]+[
        (62341,4791,"act_CRASH1"),
        *[(b,5447,"act_TWINTECH_BALL_DOCK6") for b in (64634,66642)],
        (67538,6327,"act_CRASH1"),(70014,1055,"act_CRASH1"),(70482,5721,"-"),
    ],
)
ROUTES["dec-to-credits"] = (
    "dec",96550,ROUTES["dec-to-throne"][2]+["labext"],
    ROUTES["dec-to-throne"][3]+[
        *[(b,5813,"NINAHAND") for b in (73377,74525,75702)],
        *[(b,5813,"act_NINA") for b in (73536,74686,75861)],
        (76869,6055,"CORTEXLASER"),(78921,6055,"CORTEXLASER"),
        (79827,5561,"-"),(81157,5561,"-"),
    ],
)
ROUTES["rpi-corea"] = (
    "rpi",154366,["corea","coreb"],
    [*[(b,5447,"act_TWINTECH_BALL_DOCK6") for b in (149055,151799)],
     (150127,1055,"TWINTECH_BOMB"),(150369,5221,"act_CRASH"),(152604,1055,"act_CRASH"),
     *[(b,5425,"act_CRASH") for b in (152723,152772,152821,153158,153247,153419)],
     (153941,4167,"act_CRASH")],
)
ROUTES["rpi-coreb"] = (
    "rpi",162554,ROUTES["rpi-corea"][2]+["corec"],
    ROUTES["rpi-corea"][3]+[
        *[(b,4167,"act_CRASH") for b in (154597,156876,156897,159944,159947,159990,160000)],
        (157511,1055,"act_CRASH"),(160451,5221,"act_CRASH"),
        (162067,5447,"act_TWINTECH_BALL_DOCK6"),
    ],
)
ROUTES["rpi-corec"] = (
    "rpi",176978,ROUTES["rpi-coreb"][2]+["cored"],
    ROUTES["rpi-coreb"][3]+[
        *[(b,1055,"act_CRASH") for b in (162780,165029,167597,170067,176807)],
        *[(b,5425,"act_CRASH") for b in (168004,168396,168821,169319)],
        (175957,4167,"act_CRASH"),(176054,5221,"act_CRASH"),
    ],
)
ROUTES["ng-coreb"] = (
    "slr2",452182,["corea","coreb"],
    [*[(b,5447,"act_TWINTECH_BALL_DOCK6") for b in (438645,441389,451697)],
     (439717,1055,"TWINTECH_BOMB"),(439961,5221,"act_CRASH"),(442194,1055,"act_CRASH"),
     *[(b,5425,"act_CRASH") for b in (442313,442362,442411,442748,442837,443009)],
     (447182,1055,"act_CRASH"),(450042,5221,"act_CRASH"),
    ],
)
ROUTES["ng-corec"] = (
    "slr2",466674,ROUTES["ng-coreb"][2]+["corec"],
    ROUTES["ng-coreb"][3]+[
        *[(b,1055,"act_CRASH") for b in (452411,454954,457531,460001,466506)],
        *[(b,5425,"act_CRASH") for b in (457911,458330,458770,459253)],
        (465500,4167,"act_CRASH"),(465753,5221,"act_CRASH"),
    ],
)
ROUTES["ng-cored"] = (
    "slr2",480317,ROUTES["ng-corec"][2]+["cored","pretreas"],
    ROUTES["ng-corec"][3]+[
        *[(b,1055,"act_CRASH") for b in (467036,471294,473625,475879,478187)],
        (467256,4167,"act_CRASH"),(468594,5221,"act_CRASH"),(475278,5221,"act_CRASH"),
        (480178,5197,"act_CRASH"),
    ],
)
ROUTES["ng-to-credits"] = (
    "slr2",518300,ROUTES["ng-cored"][2]+["treasure","afttreas","throne","labext"],
    ROUTES["ng-cored"][3]+[
        (480497,1055,"act_CRASH"),(481401,4791,"act_CRASH"),
        *[(b,5447,"act_TWINTECH_BALL_DOCK6") for b in (480649,485241,487345)],
        *[(b,5573,"act_DRONE_SOLDIER2") for b in (483349,483389)],
        (488295,6327,"act_CRASH"),(490745,1055,"act_CRASH"),(491216,5721,"-"),
        *[(b,5813,"NINAHAND") for b in (494284,495432,496534)],
        *[(b,5813,"act_NINA") for b in (494443,495593,496768)],
        (497776,6055,"CORTEXLASER"),(499817,6055,"CORTEXLASER"),
        (500734,5561,"-"),(502904,5561,"-"),
    ],
)
ENDINGS = {
    # Prefix, last matching boundary, Cortex hits, Mecha shots, state changes.
    "ant-agony-to-credits": ("ant-agony",55000,128,31,
        (55701,56265,59807,60274,62593,63138,63854,64563,78723)),
    "dec-to-credits": ("dec-to-throne",72000,129,88,
        (72127,72691,76233,76700,79013,79558,81169,81878,96038)),
    "ng-to-credits": ("ng-cored",480317,128,155,
        (493034,493598,497141,497608,499909,500454,502908,503617,517777)),
}
SPECIAL_STATES={"dec":QA/"dec"/"20532.ps2st", "rpi":QA/"ng"/"rpi0"/"148451.ps2st",
                "slr2":QA/"ng"/"slr2"/"438041.ps2st"}
CHAPTER_CARDS = {"lab-to-boiler":13, "ant-agony":22, "ant-agony-to-credits":22}


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def validate(name, rerun=None):
    chapter,stop,expected,graphs=ROUTES[name]
    card=CHAPTER_CARDS.get(name)
    state=None if card else SPECIAL_STATES.get(chapter,QA/"entries"/chapter/"3200.ps2st")
    opts=dict(chunk=chapter,story=dict(story=card,area=card,open=card)) if card else dict(
        state=state,extra=("--disc-speed","console"),testcfg=chapter=="slr2")
    source=HOME/name
    recording=source/"route.padlog"
    target=source
    if rerun:
        run=Path("ice-proof")/rerun/name
        drive(run.as_posix(),stop,readpad(recording),**opts)
        target=QA/run
    result=json.loads((target/"result.json").read_text())
    command=result["cmd"]
    assert command.count("--play-pad")==1 and "--autopilot" not in command
    if card:
        assert "--load-state" not in command and result["initial"]==chapter
        assert result["seed"]["story"]==opts["story"]
    else:
        assert command.count("--load-state")==1
        assert Path(command[command.index("--load-state")+1]).resolve()==state.resolve()
        if chapter=="slr2":
            assert command[command.index("--config")+1]=="none"
            assert min(readpad(recording))==438042
            previous={"ng-corec":"ng-coreb","ng-cored":"ng-corec"}.get(name)
            if previous:
                prefix=readpad(HOME/previous/"route.padlog")
                assert {k:v for k,v in readpad(recording).items() if k<=ROUTES[previous][1]}==prefix
    assert result["complete"] and result["dead"]==0
    assert result["end"][0]==stop and result["end"][2]==expected[-1]
    visited={key.split("\\")[-1]:n for key,n in result["visited"].items()}
    assert list(visited)==list(dict.fromkeys(expected)),(name,visited)
    passages=[[n,chunk] for n,pos,chunk,dead in result["events"]]
    assert [chunk for n,chunk in passages]==expected,(name,passages)
    text=(target/"err.log").read_text(errors="replace")
    losses=loss_report(text)
    assert losses["no_loss"],(name,losses)
    log=text.splitlines()
    starts=[line for line in log if line.startswith("[cs.starts]")]
    for boundary,graph,origin in graphs:
        assert any(f" b {boundary}:" in x and f" runs {graph} <- " in x and x.endswith(origin)
                   for x in starts),(name,boundary,graph,origin)
    assert not any("[te.test]" in line or "Restarting (22)" in line or " runs 4895 <- " in line for line in log)
    if "gpa09" in expected:
        assert [int(line.split(" b ")[1].split(":")[0]) for line in starts
                if "act_BATTLESHIP_NGIN_POST2 r0 runs 2937 <-" in line]==[20288,21849,23457]
    final={}
    if name in ENDINGS:
        stem,limit,hits,fire,frames=ENDINGS[name]
        prefix=readpad(HOME/stem/"route.padlog")
        assert {b:v for b,v in readpad(recording).items() if b<=limit}=={b:v for b,v in prefix.items() if b<=limit}
        assert "--skip-movies" in command
        counts={
            "generators":text.count("runs 5813 "),
            "cortex_hits":text.count("runs 6055 <- CORTEXLASER"),
            "mecha_fire":text.count("runs 5561 "),
        }
        assert counts==dict(generators=6,cortex_hits=hits,mecha_fire=fire),counts
        names=("Watching","Playing")*3+("Watching","Credits","Playing")
        for frame,state_name in zip(frames,names,strict=True):
            assert f"game state @ boundary {frame}: {state_name} (" in text,(frame,state_name)
        for movie in ("B04_A","H04_DA","H04_DB"):
            assert f"movie: \\FMV\\{movie}.PSS;1 skipped (skip movies)" in text
        assert passages[-1]==[frames[-1],"labext"]
        final["ending"]=dict(**counts,credits=frames[-2],lab=frames[-1],skip_movies=True)
    return dict(**final,name=name, source=chapter if card else state.relative_to(QA).as_posix(), chapter_card=card,
                route=recording.relative_to(QA).as_posix(),
                stop=stop, end=result["end"], dead_samples=result["dead"], visited=visited, passages=passages, behaviors=graphs, loss_report=losses,
                exe_sha256=result["exe_sha256"], state_sha256=None if card else digest(state), pad_sha256=digest(recording))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--rerun",help="Create a fresh directory of replays under ice-proof")
    cli.add_argument("--route",choices=list(ROUTES))
    args=cli.parse_args()
    if args.rerun and (not args.rerun.isidentifier() or (HOME/args.rerun).exists()):
        cli.error("--rerun requires a new directory name")
    names=[args.route] if args.route else ROUTES
    rows=[validate(n,args.rerun) for n in names]
    for r in rows:
        print(r["name"],r["visited"],r["end"])
    if not args.route:
        out=HOME/args.rerun if args.rerun else HOME
        (out/"checks.json").write_text(json.dumps(rows,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
