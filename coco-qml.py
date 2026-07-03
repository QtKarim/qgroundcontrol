#!/usr/bin/env python3
"""QML coverage for Coco builds (see COCO.md). Requires COCOQML_DIR pointing
at the unpacked CocoQML archive (Qt Account download matching the Coco
version).

Commands:
  plugin          Build the CocoQML tracker plugin with QGC's Qt and embed
                  it in the staging deployment.
  install-plugin  Re-embed the tracker plugin (each build redeploys staging
                  without it; the Squish bdd_hooks also do this).
  instrument      Instrument all .qml/.js sources in place (backups:
                  *.qmlbak/*.jsbak), repair known scanner defects and write
                  QGroundControl.qml.csmes. Rebuild afterwards.
  restore         Undo the instrumentation.

The Coco build directory is auto-detected under build/; pass --build-dir to
override. The app writes <name>_qml.csexe on clean exit (see COCOQML_OUTPUT).
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
QML_SOURCE_DIR = ROOT / "src"
BLACKLIST = ROOT / "coco-qml-blacklist.txt"
FIXUP = ROOT / "coco-qml-fixup.py"

# Where the Qt deploy step places QML modules, relative to the staging
# deployment: inside the bundle on macOS, next to the executable elsewhere.
STAGING_QML_CANDIDATES = (
    Path("QGroundControl.app/Contents/Resources/qml"),  # macOS
    Path("qml"),                                        # Windows / Linux
    Path("usr/qml"),                                    # Linux AppDir staging
)


def fail(message):
    print("error: " + message, file=sys.stderr)
    sys.exit(1)


def find_build_dir(explicit):
    if explicit:
        build_dir = Path(explicit).resolve()
        if not (build_dir / "CMakeCache.txt").is_file():
            fail("no CMakeCache.txt in %s" % build_dir)
        return build_dir
    env = os.environ.get("QGC_COCO_BUILD_DIR")
    if env:
        return find_build_dir(env)
    candidates = []
    for cache in (ROOT / "build").glob("*/CMakeCache.txt"):
        text = cache.read_text(errors="replace")
        # Either the QGC_ENABLE_COCO flag or (legacy) an explicitly passed
        # cocoplugin toolchain marks a Coco build directory.
        if ("QGC_ENABLE_COCO:BOOL=ON" in text
                or re.search(r"^CMAKE_TOOLCHAIN_FILE:.*cocoplugin", text, re.M)):
            candidates.append(cache.parent)
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        fail("no build directory with QGC_ENABLE_COCO=ON found under build/; "
             "configure one or pass --build-dir")
    fail("several Coco build directories found (%s); pass --build-dir"
         % ", ".join(c.name for c in candidates))


def cache_value(build_dir, key):
    for line in (build_dir / "CMakeCache.txt").read_text(errors="replace").splitlines():
        if line.startswith(key + ":"):
            return line.split("=", 1)[1]
    return ""


def qt_prefix(build_dir):
    """Qt installation prefix used by this build (from Qt6_DIR or CMAKE_PREFIX_PATH)."""
    qt6_dir = cache_value(build_dir, "Qt6_DIR")
    if qt6_dir:
        return Path(qt6_dir).parents[2]  # <prefix>/lib/cmake/Qt6
    for entry in cache_value(build_dir, "CMAKE_PREFIX_PATH").split(";"):
        if entry and (Path(entry) / "bin").is_dir():
            return Path(entry)
    fail("could not determine the Qt prefix from %s/CMakeCache.txt" % build_dir)


def exe(path):
    return path.with_suffix(".exe") if os.name == "nt" else path


def cocoqml_dir():
    env = os.environ.get("COCOQML_DIR")
    if not env or not Path(env).is_dir():
        fail("COCOQML_DIR must point at the unpacked CocoQML archive "
             "(cocoqml-<version>-dev-<platform> from the Qt Account portal)")
    return Path(env)


def scanner_path():
    scanner = exe(cocoqml_dir() / "bin" / "cocoqmlscanner")
    if not scanner.is_file():
        fail("cocoqmlscanner not found at %s" % scanner)
    return scanner


def qmlimportscanner_path(prefix):
    for candidate in (exe(prefix / "libexec" / "qmlimportscanner"),
                      exe(prefix / "bin" / "qmlimportscanner")):
        if candidate.is_file():
            return candidate
    fail("qmlimportscanner not found under %s" % prefix)


def make_tool():
    """The make program matching the qmake spec on this host."""
    if os.name != "nt":
        return ["make"]
    for tool in ("jom", "nmake"):  # MSVC (run from a VS/Qt command prompt)
        if shutil.which(tool):
            return [tool]
    if shutil.which("mingw32-make"):
        return ["mingw32-make"]
    fail("no make tool found (jom/nmake need a Visual Studio command prompt)")


def qml_dirs(build_dir):
    dirs = [QML_SOURCE_DIR]
    generated = build_dir / "src" / "AppSettings" / "generated"
    if generated.is_dir():
        dirs.append(generated)
    return dirs


def staging_qml_dir(build_dir):
    staging = build_dir / "staging"
    for candidate in STAGING_QML_CANDIDATES:
        if (staging / candidate).is_dir():
            return staging / candidate
    return None


def cmd_plugin(build_dir):
    plugin_build = build_dir / "cocoqml-trackerplugin"
    plugin_build.mkdir(parents=True, exist_ok=True)
    qmake = exe(qt_prefix(build_dir) / "bin" / "qmake")
    qmake_cmd = [str(qmake), str(cocoqml_dir() / "trackerplugin")]
    if sys.platform == "darwin":
        # Qt 6.10's qyieldcpu.h calls the __yield() intrinsic, which recent
        # Xcode clangs only declare through <arm_acle.h>.
        qmake_cmd.append("QMAKE_CXXFLAGS += -include arm_acle.h")
    subprocess.run(qmake_cmd, cwd=plugin_build, check=True)
    subprocess.run(make_tool(), cwd=plugin_build, check=True)
    if not (plugin_build / "QmlJsCoverage").is_dir():
        fail("plugin built but %s/QmlJsCoverage is missing" % plugin_build)
    cmd_install_plugin(build_dir)


def cmd_install_plugin(build_dir):
    plugin = build_dir / "cocoqml-trackerplugin" / "QmlJsCoverage"
    if not plugin.is_dir():
        fail("tracker plugin not built yet; run '%s plugin' first" % sys.argv[0])
    dest_root = staging_qml_dir(build_dir)
    if dest_root is None:
        print("staging deployment has no qml directory (yet); run a build first.")
        print("Fallback: run the app with QML_IMPORT_PATH=%s" % plugin.parent)
        sys.exit(1)
    shutil.copytree(plugin, dest_root / "QmlJsCoverage", dirs_exist_ok=True)
    print("Tracker plugin installed into %s" % (dest_root / "QmlJsCoverage"))
    print("(apps run outside the deployment still need QML_IMPORT_PATH=%s)" % plugin.parent)


def cmd_instrument(build_dir):
    csmes = build_dir / "QGroundControl.qml.csmes"
    dirs = [str(d) for d in qml_dirs(build_dir)]
    subprocess.run([str(scanner_path()), "-B", str(BLACKLIST), "-c", str(csmes)] + dirs,
                   check=True)
    sweep = qmlimportscanner_path(qt_prefix(build_dir))
    subprocess.run([sys.executable, str(FIXUP), "--qmlimportscanner", str(sweep)] + dirs,
                   check=True)
    print()
    print("QML program database: %s" % csmes)
    print("Now rebuild so the instrumented QML is compiled in, then run "
          "'%s install-plugin' to re-embed the tracker in the redeployed staging."
          % sys.argv[0])


def cmd_restore(build_dir):
    subprocess.run([str(scanner_path()), "-r"] + [str(d) for d in qml_dirs(build_dir)],
                   check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["plugin", "install-plugin", "instrument", "restore"])
    parser.add_argument("--build-dir", help="Coco build directory (default: auto-detect)")
    args = parser.parse_args()

    build_dir = find_build_dir(args.build_dir)
    {"plugin": cmd_plugin,
     "install-plugin": cmd_install_plugin,
     "instrument": cmd_instrument,
     "restore": cmd_restore}[args.command](build_dir)


if __name__ == "__main__":
    main()
