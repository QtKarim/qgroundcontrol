# -*- coding: utf-8 -*-

# Step definitions for QGroundControl BDD scenarios.

import builtins
import os
import json
import subprocess
import tempfile

import names

# The MAVLink vehicle simulator (test/squish/tools/fake_vehicle.py) and the
# Python used to run it. Provide a pymavlink-capable interpreter via the
# QGC_FAKE_VEHICLE_PYTHON env var (defaults to "python3").
def _locate_fake_vehicle():
    directory = os.path.dirname(os.path.abspath(__file__))
    while directory != os.path.dirname(directory):
        candidate = os.path.join(directory, "tools", "fake_vehicle.py")
        if os.path.exists(candidate):
            return candidate
        directory = os.path.dirname(directory)
    return "fake_vehicle.py"


_FAKE_VEHICLE = _locate_fake_vehicle()
_SIM_PYTHON = os.environ.get("QGC_FAKE_VEHICLE_PYTHON", "python3")
# Where the simulated vehicle spawns (defaults to Paris; override via env vars).
_SIM_LAT = os.environ.get("QGC_FAKE_VEHICLE_LAT", "48.8566")
_SIM_LON = os.environ.get("QGC_FAKE_VEHICLE_LON", "2.3522")

# Maps the human-readable view name used in the feature files to its main view
# object and its entry in the view-select dropdown.
_views = {
    "Fly": {"view": names.flyView, "menu": names.toolbar_viewFly},
    "Plan": {"view": names.planView, "menu": names.toolbar_viewPlan},
}


def _settingsPageButton(pageName):
    """The settings page list holds one "settingsButton_<page name>" button per
    page (see src/QmlControls/AppSettings.qml), so the button for any page is
    derived from its name."""
    return {"container": names.mainWindow, "objectName": "settingsButton_" + pageName,
            "type": "SettingsButton", "visible": 1}


def _findByObjectName(obj, objectName, depth=0):
    """Return the first visible object with the given objectName under obj, or
    None (non-throwing tree walk; also usable to click objects whose QML type
    does not resolve by name)."""
    if depth > 32:
        return None
    try:
        if str(obj.objectName) == objectName and obj.visible:
            return obj
    except Exception:
        pass
    try:
        kids = object.children(obj)
    except Exception:
        kids = []
    for k in kids:
        found = _findByObjectName(k, objectName, depth + 1)
        if found is not None:
            return found
    return None


def _findVisiblePopup(obj, depth=0):
    """Return the first visible QQuickPopupItem under obj, or None. Walks the
    object tree with object.children so a missing popup yields None rather than
    raising (findAllObjects/waitForObject are unreliable/blocking here: the
    former does not match these QML objects, the latter pops the interactive
    "Object Not Found" dialog in the Squish IDE when nothing matches)."""
    if depth > 25:
        return None
    try:
        if "PopupItem" in className(obj) and obj.visible:
            return obj
    except Exception:
        pass
    try:
        kids = object.children(obj)
    except Exception:
        kids = []
    for k in kids:
        found = _findVisiblePopup(k, depth + 1)
        if found is not None:
            return found
    return None


def _dismissFirstRunPrompts():
    """A fresh QGC profile shows first-run prompt dialog(s) (e.g. the initial
    setup prompt) on top of the main window. They are Ok-only QGCPopupDialogs,
    so they do NOT close on Escape and must be accepted via their Ok button.
    Loops to clear a sequence of prompts; best-effort if none appear."""
    win = waitForObject(names.mainWindow, 20000)
    for _ in range(5):
        if _findVisiblePopup(win) is None:
            return
        mouseClick(waitForObject({"container": names.mainWindow,
                                  "objectName": "popupDialog_acceptButton",
                                  "type": "QGCButton", "visible": 1}))
        # Let the window settle: right after a modal popup closes the window can
        # momentarily report "not exposed", which breaks the next interaction.
        snooze(1)


def _openViewSelectDropdown():
    """Open the view-select dropdown via the QGC logo. A freshly launched or
    just-settled window can drop the first click before its toolbar is
    interactive, so click and confirm the dropdown (a visible popup) actually
    opened, retrying the click if not. The logo is clicked only while no popup
    is open, so a click that opens it late is never toggled back shut."""
    win = waitForObject(names.mainWindow, 20000)
    for _ in range(5):
        if _findVisiblePopup(win) is not None:
            return
        mouseClick(waitForObject(names.toolbar_qgcLogo))
        for _ in range(20):
            if _findVisiblePopup(win) is not None:
                return
            snooze(0.2)


@Given("QGroundControl is running")
def step(context):
    startApplication("QGroundControl")
    test.compare(waitForObjectExists(names.mainWindow).visible, True,
                 "Main application window is visible")
    _dismissFirstRunPrompts()


@Step("I open the view-select dropdown")
def step(context):
    _openViewSelectDropdown()


@Step('I select the "|word|" view')
def step(context, viewName):
    mouseClick(waitForObject(_views[viewName]["menu"]))


@Step('the "|word|" view is visible')
def step(context, viewName):
    test.compare(waitForObjectExists(_views[viewName]["view"]).visible, True,
                 viewName + " view is visible")


@Step('the "|word|" view is hidden')
def step(context, viewName):
    test.compare(waitForObjectExists(_views[viewName]["view"]).visible, False,
                 viewName + " view is hidden")


@Step("I open the Application Settings view")
def step(context):
    _openViewSelectDropdown()
    mouseClick(waitForObject({"container": names.mainWindow, "objectName": "toolbar_viewSettings",
                              "type": "SubMenuButton", "visible": 1}))


@Step("the settings page list is shown")
def step(context):
    test.compare(waitForObjectExists(names.settings_buttonList).visible, True,
                 "Settings page list is visible")


@Step("I capture a settings object snapshot")
def step(context):
    snapshotPath = os.path.join(os.environ.get("TMPDIR", "/tmp"),
                                "qgc_settings_snapshot.xml")
    saveObjectSnapshot(waitForObject(names.mainWindow), snapshotPath)
    test.log("Saved settings object snapshot to " + snapshotPath)


@Step('I open the "|any|" settings page')
def step(context, pageName):
    mouseClick(waitForObject(_settingsPageButton(pageName)))


@Step('the "|any|" settings page is selected')
def step(context, pageName):
    test.compare(waitForObjectExists(_settingsPageButton(pageName)).checked, True,
                 pageName + " settings page is selected")


@Step('the "|any|" settings page is not selected')
def step(context, pageName):
    test.compare(waitForObjectExists(_settingsPageButton(pageName)).checked, False,
                 pageName + " settings page is not selected")


# --- Mission flight (drives the MAVLink simulator) -------------------------

@Given("a simulated vehicle is connected")
def step(context):
    startApplication("QGroundControl")
    win = waitForObject(names.mainWindow, 20000)
    _dismissFirstRunPrompts()
    resultsPath = os.path.join(tempfile.gettempdir(), "qgc_mission_result.json")
    try:
        os.remove(resultsPath)
    except OSError:
        pass
    sim = subprocess.Popen([_SIM_PYTHON, _FAKE_VEHICLE, "--auto-fly", "--speed", "60",
                            "--lat", _SIM_LAT, "--lon", _SIM_LON,
                            "--results-file", resultsPath])
    context.userData = {"sim": sim, "results": resultsPath}
    connected = False
    for _ in range(30):
        if _findByObjectName(win, "toolbar_flightModeIndicator") is not None:
            connected = True
            break
        snooze(1)
    test.verify(connected, "Simulated vehicle connected")


@Step('I plan a mission with a takeoff and "|integer|" waypoints')
def step(context, count):
    # Squish shadows the builtin int/bool with Qt types, so use builtins.int to
    # get a plain Python int usable for slicing.
    count = builtins.int(str(count))
    win = waitForObject(names.mainWindow, 20000)
    _openViewSelectDropdown()
    mouseClick(waitForObject(names.toolbar_viewPlan))

    mapItem = None
    for _ in range(20):
        mapItem = _findByObjectName(win, "planView_map")
        if mapItem is not None:
            break
        snooze(0.5)
    test.verify(mapItem is not None, "Plan view map is shown")

    # Seed the mission with a takeoff at the map center. This also sets the
    # planned home position, without which the Plan toolstrip stays disabled
    # (MissionController::homePositionSet). insertTakeoffItemAfterCurrent is a
    # PlanView function callable directly through the object reference.
    planView = _findByObjectName(win, "mainView_plan")
    planView.insertTakeoffItemAfterCurrent()
    snooze(1.5)
    _dismissFirstRunPrompts()

    # The Waypoint tool is enabled once a home position exists.
    waypointTool = None
    for _ in range(20):
        waypointTool = _findByObjectName(win, "planToolStrip_waypointButton")
        try:
            if waypointTool is not None and waypointTool.enabled:
                break
        except Exception:
            pass
        snooze(0.5)
    mouseClick(waypointTool)
    snooze(0.8)

    # Add waypoints by clicking the map.
    w = float(mapItem.width)
    h = float(mapItem.height)
    offsets = [(0.55, 0.42), (0.63, 0.50), (0.50, 0.60), (0.42, 0.50), (0.60, 0.62)]
    for fx, fy in offsets[:count]:
        mouseClick(mapItem, int(w * fx), int(h * fy), 0, MouseButton.LeftButton)
        snooze(0.8)


@Step("I upload the mission to the vehicle")
def step(context):
    win = waitForObject(names.mainWindow, 20000)
    upload = _findByObjectName(win, "planToolbar_uploadButton")
    test.verify(upload is not None, "Upload button is available")
    mouseClick(upload)


@Step("the vehicle flies the mission to completion")
def step(context):
    resultsPath = context.userData["results"]
    data = None
    for _ in range(90):
        if os.path.exists(resultsPath):
            try:
                data = json.load(open(resultsPath))
            except (ValueError, OSError):
                data = None
            if data and data.get("completed"):
                break
        snooze(1)
    context.userData["result_data"] = data
    test.verify(data is not None and data.get("completed"), "Mission flown to completion")
    if data:
        test.compare(len(data["waypoints_reached"]), data["waypoints_total"],
                     "Every mission waypoint was reached")


@Step("the mission results are recorded")
def step(context):
    data = context.userData.get("result_data")
    test.verify(data is not None, "Mission results are available")
    if data:
        test.log("Mission results: %d/%d waypoints reached in %ss (final %.5f, %.5f)"
                 % (len(data["waypoints_reached"]), data["waypoints_total"],
                    data["duration_s"], data["final_lat"], data["final_lon"]))
