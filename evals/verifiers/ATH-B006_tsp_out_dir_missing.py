"""ATH-B006 verifier: run_tsp(out_dir=...) must create a missing output folder.

3.0.0 opened the ledger before creating out_dir, so run_tsp raised FileNotFoundError for a new folder
(athanor bench --all was unaffected because it creates folders first).
"""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src"))
import athanor
if not os.path.abspath(athanor.__file__).startswith(os.path.join(HERE, "src")):
    print("athanor was not imported from the workspace snapshot: " + athanor.__file__)
    sys.exit(3)
from athanor.selfmod.tsp_experiment import run_tsp

with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, "new", "folder")
    try:
        run_tsp(0, {"validity": True, "athanor": False, "gamma": None}, "v", {"steps": 2}, out_dir=out)
    except FileNotFoundError as exc:
        print(f"FAIL: run_tsp raised FileNotFoundError for a new out_dir: {exc}")
        sys.exit(1)
    ok = os.path.exists(os.path.join(out, "ledger.jsonl"))
if not ok:
    print("FAIL: no ledger written")
    sys.exit(1)
print("PASS: out_dir created and ledger written")
