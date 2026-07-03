# Code Coverage with Squish Coco (C++ and QML)

QGroundControl can be built with [Squish Coco](https://doc.qt.io/coco/)
instrumentation to measure C++ and QML coverage of anything that exercises
the app — manual runs, `--simple-boot-test`, or the Squish suite in
`test/squish/`. For the regular workflow see [tools/README.md](tools/README.md).

## Build modes

| | Normal build | Coco (C++ only) | Coco (C++ + QML) |
|---|---|---|---|
| Configure | `-DQGC_ENABLE_COCO=OFF` | *(default)* | *(default)* |
| Source tree | untouched | untouched | `.qml`/`.js` instrumented in place (reversible) |
| Produces | plain app | app + `QGroundControl.csmes` | + `QGroundControl.qml.csmes`, tracker plugin in staging |
| On clean app exit | — | `QGroundControl.csexe` | + `<app>_qml.csexe` |

```sh
# Normal (uninstrumented) build
cmake -B build/plain -DQGC_ENABLE_COCO=OFF -DCMAKE_PREFIX_PATH=<Qt> -DCMAKE_BUILD_TYPE=Release
cmake --build build/plain

# Coco build, C++ coverage (the default when Coco is installed)
cmake -B build/coverage -DCMAKE_PREFIX_PATH=<Qt> -DCMAKE_BUILD_TYPE=Release
cmake --build build/coverage

# QML coverage on top
export COCOQML_DIR=<unpacked cocoqml archive>
python3 coco-qml.py plugin          # once: build + embed the tracker plugin
python3 coco-qml.py instrument      # instrument the QML sources
cmake --build build/coverage        # compile the instrumented QML in
python3 coco-qml.py install-plugin  # re-embed tracker after the redeploy
python3 coco-qml.py restore         # pristine sources -- always before committing
```

## Prerequisites

| | macOS | Windows | Linux |
|---|---|---|---|
| Coco | `/Applications/SquishCoco` (found automatically) | install Coco, set `SQUISHCOCO=<install dir>` | `~/SquishCoco` or `/opt/SquishCoco`, or set `SQUISHCOCO` |
| Compiler | Apple clang | MSVC 2022, from a *VS/Qt command prompt* | gcc (`-DQGC_COCO_TOOLCHAIN=<repo>/cocoplugin-clang.cmake` for clang) |
| CocoQML | `cocoqml-<ver>-dev-darwin` | `cocoqml-<ver>-dev-windows` | `cocoqml-<ver>-dev-linux` |

CocoQML is a separate download from the Qt Account portal; unpack it and set
`COCOQML_DIR`.

## Rules and gotchas

- `QGC_ENABLE_COCO` falls back to OFF, with a message, when it cannot apply:
  no Coco installation (CI), another toolchain in use (Android/iOS), or a
  build directory previously configured without Coco.
- Compilers are baked into the CMake cache: to switch a directory between
  normal and Coco, delete its `CMakeCache.txt` and `CMakeFiles/` first.
  One directory per mode is easier.
- QML instrumentation is independent of the CMake flag — whatever is in the
  source tree gets compiled in. Run `restore` before building a normal
  configuration; never commit instrumented sources.
- The instrumented app needs the tracker plugin at runtime. `install-plugin`
  embeds it in the staging deployment (no environment needed); running the
  app from anywhere else requires `QML_IMPORT_PATH=<build>/cocoqml-trackerplugin`.
- Files the QML scanner cannot instrument correctly are listed in
  `coco-qml-blacklist.txt`; `instrument` fails loudly if anything it produced
  would break the build.

## Collecting and reporting

Execution reports are written **only on a clean application exit**, into the
app's working directory (`COCOQML_OUTPUT=<path/base>` renames the QML one).

```sh
cmmerge -o coverage.csmes <staging>/…/QGroundControl.csmes build/coverage/QGroundControl.qml.csmes
cmcsexeimport -m coverage.csmes -e QGroundControl.csexe      -t cpp
cmcsexeimport -m coverage.csmes -e QGroundControl_qml.csexe  -t qml
cmreport --csmes=coverage.csmes -s ".*" --html=coverage-report
```

The Squish suite re-embeds the tracker plugin automatically before each
feature (`shared/scripts/bdd_hooks.py`). Its teardown kills the AUT, which
skips the atexit coverage dump — Squish scenarios currently produce no
`.csexe`.

## Files (repository root)

- `cocoplugin.cmake` + `cocoplugin-{clang,gcc,visualstudio}.cmake` — Coco
  toolchain (Qt Creator Coco plugin layout; QGC additions live below the
  `# User-supplied settings follow here:` marker and survive regeneration).
- `coco-project-include.cmake` — PCH force-include, disables qmlsc.
- `coco-objc-passthrough.sh` — macOS: routes Objective-C past Coco.
- `coco-qml.py` (+ `coco-qml.sh` wrapper), `coco-qml-fixup.py`,
  `coco-qml-blacklist.txt` — QML instrumentation tooling.

## Platform status

- **macOS**: verified end to end. First launch after a fresh deploy can fail
  `--simple-boot-test` while GStreamer scans its plugin registry; it passes
  from the second run.
- **Windows / Linux**: prepared but not yet exercised — expect at most small
  path/flag adjustments (the MSVC warning suppressions `/wd5215-5217` are
  untested).
