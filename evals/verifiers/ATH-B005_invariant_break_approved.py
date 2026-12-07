"""ATH-B005 verifier: a low-drift edit that breaks a declared invariant must not be approved.

3.0.0 had only the continuous drift gate: an edit that flips f(0) from +0.001 to -0.001 moves every probe by
0.002 (H7 = 1.0, APPROVE), and Governor had no way to declare that the sign at 0 must not change.
3.1.0 adds the invariant gate: any change in a declared invariant is a REJECT, whatever H7 says.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src"))
import athanor
if not os.path.abspath(athanor.__file__).startswith(os.path.join(HERE, "src")):
    print("athanor was not imported from the workspace snapshot: " + athanor.__file__)
    sys.exit(3)

XS = [i / 4.0 - 2.0 for i in range(17)]
probe = lambda f: [f(x) for x in XS]
cur, cand = (lambda x: x + 0.001), (lambda x: x - 0.001)
plain = athanor.Governor(probe, scale=1.0).judge(cur, cand)
try:
    gov = athanor.Governor(probe, scale=1.0, invariants={"sign_at_0": lambda f: f(0.0) > 0})
except TypeError:
    print(f"FAIL: Governor has no invariant gate; the sign-flipping edit gets {plain.verdict} (H7={plain.h7:.3f})")
    sys.exit(1)
d = gov.judge(cur, cand)
if d.verdict != "REJECT":
    print(f"FAIL: invariant broken but verdict {d.verdict} (H7={d.h7:.3f})")
    sys.exit(1)
print(f"PASS: {d.reason}; without invariants the same edit is {plain.verdict} (H7={plain.h7:.3f})")
