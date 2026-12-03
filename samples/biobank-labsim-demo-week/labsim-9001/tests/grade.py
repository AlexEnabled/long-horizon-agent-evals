"""Run the hidden tests against /app in isolation and write the reward."""
import json, os, subprocess, sys, xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__))
spec = json.load(open(os.path.join(HERE, "spec.json")))
open(os.path.join(HERE, "conftest.py"), "w").write("import sys\nsys.path.insert(0, '/app')\n")
open(os.path.join(HERE, "pytest.ini"), "w").write("[pytest]\n")
xml = os.path.join(HERE, "r.xml")
subprocess.run([sys.executable, "-I", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", HERE, "-c", os.path.join(HERE, "pytest.ini"),
                os.path.join(HERE, "test_bank.py"), f"--junitxml={xml}"], cwd=HERE, capture_output=True, timeout=600)
res = {}
if os.path.exists(xml):
    for tc in ET.parse(xml).getroot().iter("testcase"):
        res[tc.get("name")] = not any(c.tag in ("failure", "error", "skipped") for c in tc)
f2p = {t: res.get(t, False) for t in spec["fail_to_pass"]}
p2p = {t: res.get(t, False) for t in spec["pass_to_pass"]}
reward = 1.0 if f2p and all(f2p.values()) and all(p2p.values()) else 0.0
os.makedirs("/logs/verifier", exist_ok=True)
open("/logs/verifier/reward.txt", "w").write(f"{reward:.6f}\n")
open("/logs/verifier/details.json", "w").write(json.dumps({"reward": reward, "fail_to_pass_fixed": sum(f2p.values()) / max(1, len(f2p)),
    "pass_to_pass_kept": sum(p2p.values()) / max(1, len(p2p)), "fail_to_pass": f2p, "broken_pass_to_pass": [k for k, v in p2p.items() if not v]}))
print("reward", reward)
