"""The survey's steps after the scan, as run_chain.sh has them in order, each as soon as what it reads is there, a few at
a time. Not run_rest.sh, nor the checks of section 4.11 (zen_exploit_checks.py, zen_exploit_gaps.py): README.md, Running
the survey, has the whole order. Usage: run_chain.py [jobs] [only these steps ...]"""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
B = ("Minor Breach", "Major Breach", "Crusher", "Roar of Alkosh", "Exploitation")
# step: (where its printed report goes, the steps it waits for, arguments)
STEPS = {
    "load": ("logs/load.log", (), ()),
    "standard": ("logs/standard.log", ("load",), ()),
    "build_pairs": ("logs/build_pairs.log", ("load", "standard"), ()),
    "instances_all": ("out/instances_all.txt", (), ("4",)),
    "id_census": ("out/id_census.txt", (), ()),
    "zen_scan": ("logs/zen_scan.log", ("load",), ("4",)),
    "reach": ("out/reach.txt", ("load",), ()),
    "critrate": ("out/critrate.txt", ("load",), ()),
    "build_critpairs": ("logs/build_critpairs.log", ("load",), ()),
    "critmult": ("out/critmult.txt", ("build_critpairs",), ()),
    "horn": ("out/horn.txt", ("load",), ()),
    "provided": ("out/provided.txt", ("load",), ()),
    "snapshot": ("out/snapshot.txt", ("load",), ()),
    "sister_by_version": ("logs/sister_by_version.log", ("load",), ()),
    "cast_groups": ("out/cast_groups.txt", ("load",), ()),
    "knife_join": ("logs/knife_join.log", ("load",), ()),
    "wild_adaptation": ("logs/wild_adaptation.log", ("knife_join",), ()),
    "zen_count": ("out/zen_count.txt", ("zen_scan", "build_pairs"), ()),
    "effects": ("out/effects.txt", ("build_pairs",), ()),
    "statpairs": ("out/statpairs.txt", ("build_pairs",), ()),
    "armour_model": ("out/armour_model.txt", ("build_pairs",), ()),
    "armour_buckets": ("out/armour_buckets.txt", ("armour_model",), B),
    "patched_check": ("out/patched_check.txt", ("build_pairs",), ()),
    "checks": ("out/checks.txt", ("build_pairs", "reach"), ()),
    "glyphic_strength": ("logs/glyphic_strength.log", ("build_pairs",), ()),
    "glyphic_checks": ("logs/glyphic_checks.log", ("glyphic_strength",), ()),
    "uplift": ("out/uplift.txt", ("zen_count", "critmult", "critrate", "build_pairs"), ()),
    "brought": ("logs/brought.log", ("uplift",), ()),
    "roles_all": ("logs/roles_all.log", ("uplift",), ()),
    "status_knife": ("logs/status_knife.log", ("uplift", "knife_join"), ()),
    "knife_gaps": ("logs/knife_gaps.log", ("uplift", "knife_join"), ()),
    "knife_gaps_check": ("logs/knife_gaps_check.log", ("knife_gaps",), ()),
    "make_tables": ("logs/make_tables.log", ("armour_buckets", "armour_model", "cast_groups", "checks", "critmult", "critrate", "effects", "horn",
                    "id_census", "instances_all", "patched_check", "provided", "sister_by_version", "snapshot", "statpairs", "uplift"), ()),
}
if __name__ == "__main__":
    jobs = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    only = sys.argv[2:]
    todo = {s: v for s, v in STEPS.items() if not only or s in only}
    os.makedirs("logs", exist_ok=True); os.makedirs("out", exist_ok=True)
    done, running, failed, t0 = set(), {}, set(), time.time()
    while todo or running:
        for s in [s for s, v in todo.items() if len(running) < jobs]:
            if len(running) < jobs and all(d in done or d not in STEPS or (d not in todo and d not in running and d not in failed) for d in STEPS[s][1]):
                out, _, args = todo.pop(s)
                running[s] = (subprocess.Popen([sys.executable, "-X", "utf8", s + ".py", *args], stdout=open(out, "w", encoding="utf-8"), stderr=open(f"logs/{s}.err", "w", encoding="utf-8")), time.time())
        for s, (p, t) in list(running.items()):
            if p.poll() is not None:
                del running[s]
                if p.returncode:
                    failed.add(s); print("FAIL", s, open(f"logs/{s}.err", encoding="utf-8").read()[-600:], flush=True)
                else:
                    done.add(s); print(f"ok   {s} {time.time() - t:.0f} s", flush=True)
        if failed and not running:
            print("stopped; not run:", list(todo)); sys.exit(1)
        time.sleep(0.3)
    print(f"chain done in {time.time() - t0:.0f} s")
