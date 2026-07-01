# -*- coding: utf-8 -*-

import os
import signal
import time


# Terminate the AUT at the end of each scenario so the next scenario / test case
# starts from a freshly launched QGroundControl. On macOS ApplicationContext
# exposes no kill(), and detach() does not stop the QGC GUI process (QGC also
# runs a graceful-shutdown handler on SIGTERM), so we detach and then SIGKILL it
# by pid and wait until it is gone. QGC is effectively single-instance, so a new
# instance cannot be hooked until the previous one has exited.
@OnScenarioEnd
def hook(context):
    # Stop the MAVLink simulator subprocess if a scenario started one.
    userData = getattr(context, "userData", None)
    if isinstance(userData, dict) and userData.get("sim") is not None:
        try:
            userData["sim"].terminate()
        except Exception:
            pass

    for ctx in applicationContextList():
        pid = ctx.pid
        try:
            ctx.detach()
        except Exception:
            pass
        if not pid:
            continue
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            continue
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except OSError:
                break
            time.sleep(0.1)
