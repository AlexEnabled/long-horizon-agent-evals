#!/usr/bin/env python3
"""labsim - City Biobank operations week simulator (client). The lab runs as a separate service; every command is sent
to it. Run `python3 labsim.py help` for the commands."""
import json
import os
import sys
import time
import urllib.request

URL = os.environ.get("LABSIM_URL", "http://labsim:8080")


def remote_call(argv):
    req = urllib.request.Request(URL + "/cmd", data=json.dumps({"argv": list(argv)}).encode(), headers={"Content-Type": "application/json"})
    for attempt in range(30):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())["out"]
        except OSError:
            time.sleep(1)
    return "labsim service unreachable"


if __name__ == "__main__":
    print(remote_call(sys.argv[1:]))
