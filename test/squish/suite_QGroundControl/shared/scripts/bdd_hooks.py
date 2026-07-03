# -*- coding: utf-8 -*-

import os
import shutil
import signal
import time

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), *[os.pardir] * 4))

# Where the Qt deploy step places QML modules, relative to the staging
# deployment: inside the bundle on macOS, next to the executable elsewhere.
_STAGING_QML_CANDIDATES = (
    os.path.join("QGroundControl.app", "Contents", "Resources", "qml"),  # macOS
    "qml",                                                               # Windows/Linux
    os.path.join("usr", "qml"),                                          # Linux AppDir
)


def _cocoPluginDirs():
    """(tracker plugin dir, staging qml dir) pairs for every Coco build
    directory under build/ that has built the CocoQML tracker plugin."""
    pairs = []
    buildRoot = os.path.join(_REPO_ROOT, "build")
    if not os.path.isdir(buildRoot):
        return pairs
    for entry in os.listdir(buildRoot):
        plugin = os.path.join(buildRoot, entry, "cocoqml-trackerplugin", "QmlJsCoverage")
        if not os.path.isdir(plugin):
            continue
        staging = os.path.join(buildRoot, entry, "staging")
        for candidate in _STAGING_QML_CANDIDATES:
            qmlDir = os.path.join(staging, candidate)
            if os.path.isdir(qmlDir):
                pairs.append((plugin, qmlDir))
                break
    return pairs


# Coverage builds (see COCO.md) need the CocoQML tracker plugin inside the
# staging deployment or the instrumented AUT cannot load QML; each rebuild
# redeploys staging without it, so restore the copy before every feature.
# No-op when no tracker plugin has been built.
@OnFeatureStart
def hook(context):
    for plugin, qmlDir in _cocoPluginDirs():
        try:
            dest = os.path.join(qmlDir, "QmlJsCoverage")
            libs = [f for f in os.listdir(plugin) if f != "qmldir"]
            srcLib = os.path.join(plugin, libs[0]) if libs else None
            destLib = os.path.join(dest, libs[0]) if libs else None
            if srcLib and (not os.path.isfile(destLib)
                           or os.path.getmtime(srcLib) > os.path.getmtime(destLib)):
                shutil.copytree(plugin, dest, dirs_exist_ok=True)
                test.log("Installed CocoQML tracker plugin into " + dest)
        except Exception as exc:
            test.log("CocoQML tracker plugin install skipped: %s" % exc)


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
