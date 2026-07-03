# -*- coding: utf-8 -*-

# Step definitions for QGroundControl BDD scenarios.

import builtins
import os
import json
import signal
import subprocess
import tempfile
import time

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

# Maps a settings page name (as shown on its button) to the name key used in
# the objectName of the page content loaded into the right panel
# ("settingsPage_<key>", see the generated pages in src/AppSettings).
_settingsPageKeys = {
    "General": "General",
    "Fly View": "FlyView",
    "Plan View": "PlanView",
    "ADSB Server": "ADSBServer",
    "Comm Links": "CommLinks",
    "App Logging": "AppLogging",
    "App Log Viewer": "AppLogViewer",
    "Maps": "Maps",
    "Remote ID": "RemoteID",
    "Telemetry": "Telemetry",
    "Help": "Help",
}


def _userData(context):
    if not isinstance(getattr(context, "userData", None), dict):
        context.userData = {}
    return context.userData


# --- Object tree helpers -----------------------------------------------------
#
# findAllObjects/waitForObject cannot probe QGC's QML objects without either
# missing them or blocking on a miss (see names.py), so existence checks walk
# the object tree from the main window with object.children. The settings and
# configuration panels nest deeper than 40 levels, so the depth cap is high.

def _findFirst(obj, pred, depth=0):
    """Return the first object under obj (inclusive) matching pred, or None."""
    if depth > 45:
        return None
    try:
        if pred(obj):
            return obj
    except Exception:
        pass
    try:
        kids = object.children(obj)
    except Exception:
        kids = []
    for k in kids:
        found = _findFirst(k, pred, depth + 1)
        if found is not None:
            return found
    return None


def _byObjectName(objectName):
    return lambda o: str(o.objectName) == objectName and o.visible


def _byVisibleText(text):
    def pred(o):
        return o.visible and str(o.text) == text
    return pred


def _findByObjectName(root, objectName):
    return _findFirst(root, _byObjectName(objectName))


def _findVisiblePopup(root):
    """First visible QQuickPopupItem under root (an open dropdown, dialog or
    indicator drawer), or None."""
    return _findFirst(root, lambda o: "PopupItem" in className(o) and o.visible)


def _findVisiblePopups(root, depth=0):
    """All visible QQuickPopupItems under root. Several can be open at once
    (e.g. a combo box dropdown on top of a popup dialog)."""
    popups = []
    if depth > 45:
        return popups
    try:
        if "PopupItem" in className(root) and root.visible:
            popups.append(root)
    except Exception:
        pass
    try:
        kids = object.children(root)
    except Exception:
        kids = []
    for k in kids:
        popups.extend(_findVisiblePopups(k, depth + 1))
    return popups


def _waitFor(pred, timeoutS=20, intervalS=0.5):
    """Poll pred() until truthy or timeout; return the last value."""
    result = pred()
    deadline = time.time() + timeoutS
    while not result and time.time() < deadline:
        snooze(intervalS)
        result = pred()
    return result


# --- Application lifecycle ---------------------------------------------------

def _dismissFirstRunPrompts():
    """A fresh QGC profile shows first-run prompt dialog(s) (e.g. the initial
    setup prompt) on top of the main window. They are Ok-only QGCPopupDialogs,
    so they do NOT close on Escape and must be accepted via their Ok button.
    Loops to clear a sequence of prompts; best-effort if none appear. Returns
    the number of prompts dismissed."""
    win = waitForObject(names.mainWindow, 20000)
    dismissed = 0
    for _ in range(5):
        if _findVisiblePopup(win) is None:
            return dismissed
        mouseClick(waitForObject(names.popupDialog_acceptButton))
        dismissed += 1
        # Let the window settle: right after a modal popup closes the window can
        # momentarily report "not exposed", which breaks the next interaction.
        snooze(1)
    return dismissed


def _terminateApplication():
    """Stop all attached QGC instances: clean quit first (Coco-instrumented
    builds only write coverage on a clean exit), SIGKILL as fallback. QGC is
    effectively single-instance, so a new instance cannot start until this
    completes."""
    def gone(pid, timeoutS):
        deadline = time.time() + timeoutS
        while time.time() < deadline:
            try:
                os.kill(pid, 0)
            except OSError:
                return True
            time.sleep(0.1)
        return False

    for ctx in applicationContextList():
        pid = ctx.pid
        try:
            setApplicationContext(ctx)
            waitForObject(names.mainWindow, 3000).finishCloseProcess()
        except Exception:
            pass
        if pid:
            gone(pid, 15)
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
        gone(pid, 5)


@Given("QGroundControl is running")
def step(context):
    startApplication("QGroundControl")
    test.compare(waitForObjectExists(names.mainWindow).visible, True,
                 "Main application window is visible")
    _dismissFirstRunPrompts()


@Given("QGroundControl is launched with clean settings")
def step(context):
    # --clear-settings wipes the stored settings on boot, so the app starts
    # from factory defaults and shows its first-run prompts again.
    startApplication("QGroundControl --clear-settings")
    test.compare(waitForObjectExists(names.mainWindow).visible, True,
                 "Main application window is visible")


@Then("a first-run setup prompt is shown")
def step(context):
    title = waitForObjectExists(names.popupDialog_title)
    test.compare(title.text, "Preferences", "First-run setup prompt is shown")


@When("I accept the first-run prompts")
def step(context):
    dismissed = _dismissFirstRunPrompts()
    test.verify(dismissed > 0, "At least one first-run prompt was accepted")


@Then("no popup dialog remains open")
def step(context):
    win = waitForObject(names.mainWindow, 20000)
    test.verify(_findVisiblePopup(win) is None, "No popup dialog remains open")


@When("I restart QGroundControl")
def step(context):
    _terminateApplication()
    startApplication("QGroundControl")
    test.compare(waitForObjectExists(names.mainWindow).visible, True,
                 "Main application window is visible after restart")
    _dismissFirstRunPrompts()


# --- View navigation ---------------------------------------------------------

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
        try:
            mouseClick(waitForObject(names.toolbar_qgcLogo))
        except LookupError:
            # A just-launched window can transiently report "not exposed".
            snooze(1)
            continue
        for _ in range(20):
            if _findVisiblePopup(win) is not None:
                return
            snooze(0.2)


def _openViewFromDropdown(menuEntryName):
    _openViewSelectDropdown()
    mouseClick(waitForObject(menuEntryName))
    snooze(1)


@Step("I open the view-select dropdown")
def step(context):
    _openViewSelectDropdown()


@Then("the view-select dropdown offers all application views")
def step(context):
    for name, entry in [("Fly", names.toolbar_viewFly),
                        ("Plan", names.toolbar_viewPlan),
                        ("Analyze Tools", names.toolbar_viewAnalyze),
                        ("Vehicle Configuration", names.toolbar_viewConfigure),
                        ("Application Settings", names.toolbar_viewSettings)]:
        test.compare(waitForObjectExists(entry).visible, True,
                     "View-select dropdown offers " + name)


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
    _openViewFromDropdown(names.toolbar_viewSettings)


@Step("I open the Analyze view")
def step(context):
    _openViewFromDropdown(names.toolbar_viewAnalyze)


@Step("I open the Vehicle Configuration view")
def step(context):
    _openViewFromDropdown(names.toolbar_viewConfigure)


# --- Toolbar status and indicators --------------------------------------------

def _mainStatusText():
    """The text of the main status indicator label ("Disconnected...",
    "Ready", "Armed", ...)."""
    status = waitForObject(names.toolbar_mainStatusIndicator, 10000)
    label = _findFirst(status, lambda o: className(o).startswith("QGCLabel") and o.visible)
    return str(label.text) if label is not None else ""


@Then('the toolbar status is "|any|"')
def step(context, statusText):
    test.compare(_mainStatusText(), statusText, "Toolbar status is " + statusText)


@Then('the toolbar status becomes "|any|"')
def step(context, statusText):
    _waitFor(lambda: _mainStatusText() == statusText, 30)
    test.compare(_mainStatusText(), statusText, "Toolbar status becomes " + statusText)


@Then('the toolbar status becomes one of "|any|"')
def step(context, statusList):
    accepted = [s.strip() for s in statusList.split(",")]
    _waitFor(lambda: _mainStatusText() in accepted, 45)
    finalText = _mainStatusText()
    test.verify(finalText in accepted,
                "Toolbar status %r is one of %s" % (finalText, accepted))


@Then('the GPS indicator shows "|integer|" satellites')
def step(context, satCount):
    gps = waitForObject(names.toolbar_gpsIndicator, 15000)
    label = _findFirst(gps, lambda o: "QGCLabel" in className(o) and o.visible and str(o.text))
    test.compare(str(label.text) if label else "", str(satCount),
                 "GPS indicator shows %s satellites" % satCount)


@Then('the battery indicator shows "|any|"')
def step(context, chargeText):
    batt = waitForObject(names.toolbar_batteryIndicator, 15000)
    label = _findFirst(batt, _byVisibleText(chargeText))
    test.verify(label is not None, "Battery indicator shows " + chargeText)


@Then("the flight mode indicator is shown")
def step(context):
    test.compare(waitForObjectExists(names.toolbar_flightModeIndicator).visible, True,
                 "Flight mode indicator is shown")


@When("I open the flight mode indicator drawer")
def step(context):
    mouseClick(waitForObject(names.toolbar_flightModeIndicator))
    snooze(1)


@Then("the indicator drawer is open")
def step(context):
    win = waitForObject(names.mainWindow, 20000)
    drawer = _waitFor(lambda: _findByObjectName(win, "indicatorDrawerLoader"), 10)
    test.verify(drawer is not None, "Indicator drawer is open")


@When("I close the indicator drawer")
def step(context):
    win = waitForObject(names.mainWindow, 20000)
    win.requestActivate()
    nativeType("<Escape>")
    gone = _waitFor(lambda: _findVisiblePopup(win) is None, 10)
    test.verify(gone, "Indicator drawer closed")


@Then("the plan toolbar offers the mission file actions")
def step(context):
    # With no mission items planned, the file actions are present but only
    # Open and Clear are usable; Save and Upload need plan items first.
    for name, obj in [("Open", names.planToolbar_openButton),
                      ("Save", names.planToolbar_saveButton),
                      ("Upload", names.planToolbar_uploadButton),
                      ("Clear", names.planToolbar_clearButton)]:
        test.compare(waitForObjectExists(obj).visible, True,
                     "Plan toolbar offers the %s action" % name)
    test.compare(waitForObjectExists(names.planToolbar_openButton).enabled, True,
                 "Open action is enabled without a plan")
    test.compare(waitForObjectExists(names.planToolbar_saveButton).enabled, False,
                 "Save action needs plan items")
    test.compare(waitForObjectExists(names.planToolbar_uploadButton).enabled, False,
                 "Upload action needs plan items")


# --- Screenshots and image search ---------------------------------------------

@When('I attach an application screenshot named "|any|"')
def step(context, name):
    win = waitForObject(names.mainWindow, 20000)
    try:
        test.attachImage(object.grabScreenshot(win, {"delay": 500}), name)
    except Exception:
        # Window grabs can fail while a native popup is up; fall back to the
        # whole desktop.
        test.attachDesktopScreenshot(name)


@When("I capture the toolbar logo as an image template")
def step(context):
    logo = waitForObject(names.toolbar_qgcLogo)
    img = object.grabScreenshot(logo, {"delay": 500})
    path = os.path.join(tempfile.gettempdir(), "qgc_logo_template.png")
    img.save(path)
    _userData(context)["logoTemplate"] = path
    test.log("Captured toolbar logo template (%dx%d) to %s" % (img.width, img.height, path))


@Then("the QGC logo image is present on screen")
def step(context):
    path = _userData(context).get("logoTemplate")
    test.verify(path is not None and os.path.exists(path), "Logo template was captured")
    # The desktop screenshot used by the image search is in device pixels
    # while object grabs are in logical pixels, so search across scales.
    test.imagePresent(path, {"timeout": 15000, "tolerant": True, "multiscale": True,
                             "minScale": 90.0, "maxScale": 220.0, "threshold": 99.0})


# --- Application settings ------------------------------------------------------

def _settingsPageButton(pageName):
    return names.settingsPageButton(pageName)


def _settingsPageContent(win, pageName):
    key = _settingsPageKeys.get(pageName, pageName.replace(" ", ""))
    return _findByObjectName(win, "settingsPage_" + key)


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
    snooze(0.5)
    _userData(context)["settingsPage"] = pageName


@Step('the "|any|" settings page is selected')
def step(context, pageName):
    test.compare(waitForObjectExists(_settingsPageButton(pageName)).checked, True,
                 pageName + " settings page is selected")


@Step('the "|any|" settings page is not selected')
def step(context, pageName):
    test.compare(waitForObjectExists(_settingsPageButton(pageName)).checked, False,
                 pageName + " settings page is not selected")


@Then('the "|any|" settings page content is loaded')
def step(context, pageName):
    win = waitForObject(names.mainWindow, 20000)
    content = _waitFor(lambda: _settingsPageContent(win, pageName), 10)
    test.verify(content is not None, pageName + " settings page content is loaded")


@When('I search the settings for "|any|"')
def step(context, query):
    win = waitForObject(names.mainWindow, 20000)
    win.requestActivate()
    field = waitForObject(names.settings_searchField, 10000)
    mouseClick(field)
    type(field, query)
    snooze(1)


@When("I clear the settings search")
def step(context):
    field = waitForObject(names.settings_searchField, 10000)
    field.text = ""
    snooze(1)


@Then('the "|any|" settings page button is visible')
def step(context, pageName):
    button = waitForObjectExists({"container": names.mainWindow,
                                  "objectName": "settingsButton_" + pageName,
                                  "type": "SettingsButton"})
    test.compare(button.visible, True, pageName + " settings page button is visible")


@Then('the "|any|" settings page button is hidden')
def step(context, pageName):
    button = waitForObjectExists({"container": names.mainWindow,
                                  "objectName": "settingsButton_" + pageName,
                                  "type": "SettingsButton"})
    test.compare(button.visible, False, pageName + " settings page button is hidden")


@Then('the "|any|" settings section entry is listed')
def step(context, sectionName):
    buttonList = waitForObject(names.settings_buttonList, 10000)
    entry = _waitFor(lambda: _findFirst(buttonList, _byVisibleText(sectionName)), 10)
    test.verify(entry is not None, sectionName + " settings section entry is listed")


@When('I open the "|any|" settings section entry')
def step(context, sectionName):
    buttonList = waitForObject(names.settings_buttonList, 10000)
    entry = _findFirst(buttonList, _byVisibleText(sectionName))
    test.verify(entry is not None, sectionName + " settings section entry is available")
    mouseClick(entry)
    snooze(1)


@Then('the "|any|" settings group is shown')
def step(context, groupHeading):
    win = waitForObject(names.mainWindow, 20000)
    page = _settingsPageContent(win, _userData(context).get("settingsPage", ""))
    heading = _findFirst(page, _byVisibleText(groupHeading)) if page is not None else None
    test.verify(heading is not None, groupHeading + " settings group is shown")


@Then('the "|any|" settings group is hidden')
def step(context, groupHeading):
    win = waitForObject(names.mainWindow, 20000)
    page = _settingsPageContent(win, _userData(context).get("settingsPage", ""))
    test.verify(page is not None, "Settings page content is available")
    heading = _findFirst(page, _byVisibleText(groupHeading))
    test.verify(heading is None, groupHeading + " settings group is hidden")


# --- Editing facts through the settings UI --------------------------------------

def _selectComboItem(combo, itemText):
    """Open a QML combo box and click the entry with the given text. The
    dropdown is one more visible QQuickPopupItem on top of whatever is already
    open, so all popups are searched for the entry."""
    win = waitForObject(names.mainWindow, 20000)
    alreadyOpen = len(_findVisiblePopups(win))
    mouseClick(combo)
    _waitFor(lambda: len(_findVisiblePopups(win)) > alreadyOpen, 5)
    item = None
    for popup in _findVisiblePopups(win):
        item = _findFirst(popup, _byVisibleText(itemText))
        if item is not None:
            break
    test.verify(item is not None, "Combo box offers " + itemText)
    mouseClick(item)
    snooze(1)


@When("I toggle the horizontal distance units")
def step(context):
    combo = waitForObject(names.labelledFactComboBox("Horizontal Distance"), 10000)
    current = str(combo.currentText)
    target = "Feet" if current != "Feet" else "Meters"
    _userData(context)["unitsBefore"] = current
    _userData(context)["unitsAfter"] = target
    test.log("Toggling horizontal distance units from %s to %s" % (current, target))
    _selectComboItem(combo, target)


@Then("the horizontal distance units show the toggled value")
def step(context):
    combo = waitForObject(names.labelledFactComboBox("Horizontal Distance"), 10000)
    test.compare(str(combo.currentText), _userData(context)["unitsAfter"],
                 "Horizontal distance units show the toggled value")
    test.verify(str(combo.currentText) != _userData(context)["unitsBefore"],
                "Horizontal distance units differ from the initial value")


@Then("the horizontal distance units still show the toggled value")
def step(context):
    combo = waitForObject(names.labelledFactComboBox("Horizontal Distance"), 10000)
    test.compare(str(combo.currentText), _userData(context)["unitsAfter"],
                 "Horizontal distance units kept the toggled value across a restart")


@When("I restore the horizontal distance units")
def step(context):
    combo = waitForObject(names.labelledFactComboBox("Horizontal Distance"), 10000)
    _selectComboItem(combo, _userData(context)["unitsBefore"])
    test.compare(str(combo.currentText), _userData(context)["unitsBefore"],
                 "Horizontal distance units restored to the initial value")


# --- Comm links -------------------------------------------------------------------

def _commLinkRow(win, linkName):
    return _findFirst(win, lambda o: "QGCLabel" in className(o) and o.visible
                      and str(o.text) == linkName)


@When('I add a UDP comm link named "|any|"')
def step(context, linkName):
    win = waitForObject(names.mainWindow, 20000)
    win.requestActivate()
    mouseClick(waitForObject(names.commLinks_addButton, 10000))
    test.compare(waitForObjectExists(names.popupDialog_title).text, "Add New Link",
                 "Add New Link dialog is shown")
    nameField = waitForObject({"container": names.mainWindow, "type": "QGCTextField",
                               "placeholderText": "Enter name", "visible": 1}, 10000)
    mouseClick(nameField)
    type(nameField, linkName)
    test.compare(str(nameField.text), linkName, "Link name was entered")
    typeCombo = waitForObject(names.labelledComboBox("Type"), 10000)
    if str(typeCombo.currentText) != "UDP":
        _selectComboItem(typeCombo, "UDP")
    test.compare(str(typeCombo.currentText), "UDP", "Link type is UDP")
    mouseClick(waitForObject(names.popupDialog_acceptButton))
    snooze(1)


@Then('the comm link "|any|" is listed')
def step(context, linkName):
    win = waitForObject(names.mainWindow, 20000)
    row = _waitFor(lambda: _commLinkRow(win, linkName), 10)
    test.verify(row is not None, "Comm link %s is listed" % linkName)


@Then('the comm link "|any|" is not listed')
def step(context, linkName):
    win = waitForObject(names.mainWindow, 20000)
    gone = _waitFor(lambda: _commLinkRow(win, linkName) is None, 10)
    test.verify(gone, "Comm link %s is not listed" % linkName)


@When('I delete the comm link "|any|"')
def step(context, linkName):
    win = waitForObject(names.mainWindow, 20000)
    row = _commLinkRow(win, linkName)
    test.verify(row is not None, "Comm link %s is available for deletion" % linkName)
    # The link row lays out [name label, edit icon, delete icon, connect
    # button]; the delete (trash) icon is the second image.
    icons = [k for k in object.children(object.parent(row))
             if className(k).startswith("QGCColoredImage")]
    test.verify(len(icons) >= 2, "Link row shows the edit and delete icons")
    mouseClick(icons[1])
    test.compare(waitForObjectExists(names.popupDialog_title).text, "Delete Link",
                 "Delete Link confirmation dialog is shown")
    mouseClick(waitForObject(names.popupDialog_acceptButton))
    snooze(1)


# --- Simulated vehicle ---------------------------------------------------------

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
    _userData(context).update({"sim": sim, "results": resultsPath})
    connected = _waitFor(lambda: _findByObjectName(win, "toolbar_flightModeIndicator") is not None, 30, 1)
    test.verify(connected, "Simulated vehicle connected")


# --- Analyze view -----------------------------------------------------------------

@Then('the analyze page list offers "|any|"')
def step(context, pageTitle):
    test.compare(waitForObjectExists(names.analyzePageButton(pageTitle)).visible, True,
                 "Analyze page list offers " + pageTitle)


@When('I open the "|any|" analyze page')
def step(context, pageTitle):
    mouseClick(waitForObject(names.analyzePageButton(pageTitle)))
    snooze(1)


@Then("the analyze panel reports that a vehicle is required")
def step(context):
    win = waitForObject(names.mainWindow, 20000)
    notice = _waitFor(lambda: _findFirst(win, _byVisibleText("Requires a connected vehicle")), 10)
    test.verify(notice is not None, "Analyze panel reports that a vehicle is required")


@Then('the MAVLink inspector lists the "|any|" message')
def step(context, messageName):
    win = waitForObject(names.mainWindow, 20000)
    row = _waitFor(lambda: _findFirst(win, _byVisibleText(messageName)), 20, 1)
    test.verify(row is not None, "MAVLink inspector lists " + messageName)


# --- Vehicle configuration ----------------------------------------------------------

@Then("the vehicle summary panel is selected")
def step(context):
    summary = waitForObjectExists(names.vehicleConfig_summaryButton)
    test.compare(summary.visible, True, "Vehicle summary button is visible")
    test.compare(summary.checked, True, "Vehicle summary panel is selected")


@When("I open the vehicle parameters panel")
def step(context):
    mouseClick(waitForObject({"container": names.mainWindow, "type": "ConfigButton",
                              "text": "Parameters", "visible": 1}, 10000))
    snooze(1.5)


@When('I search the parameters for "|any|"')
def step(context, query):
    win = waitForObject(names.mainWindow, 20000)
    win.requestActivate()
    field = waitForObject(names.parameterEditor_searchField, 10000)
    mouseClick(field)
    type(field, query)
    snooze(1.5)


@Then('the parameter "|any|" is listed')
def step(context, paramName):
    win = waitForObject(names.mainWindow, 20000)
    row = _waitFor(lambda: _findFirst(win, _byVisibleText(paramName)), 15, 1)
    test.verify(row is not None, "Parameter %s is listed" % paramName)


@Then('the parameter "|any|" is not listed')
def step(context, paramName):
    win = waitForObject(names.mainWindow, 20000)
    gone = _waitFor(lambda: _findFirst(win, _byVisibleText(paramName)) is None, 10)
    test.verify(gone, "Parameter %s is not listed" % paramName)


# --- Mission flight (drives the MAVLink simulator) -------------------------

@Step('I plan a mission with a takeoff and "|integer|" waypoints')
def step(context, count):
    # Squish shadows the builtin int/bool with Qt types, so use builtins.int to
    # get a plain Python int usable for slicing.
    count = builtins.int(str(count))
    win = waitForObject(names.mainWindow, 20000)
    _openViewFromDropdown(names.toolbar_viewPlan)

    mapItem = _waitFor(lambda: _findByObjectName(win, "planView_map"), 10)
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
    def waypointToolEnabled():
        tool = _findByObjectName(win, "planToolStrip_waypointButton")
        try:
            return tool if tool is not None and tool.enabled else None
        except Exception:
            return None
    waypointTool = _waitFor(waypointToolEnabled, 10)
    test.verify(waypointTool is not None, "Waypoint tool is enabled")
    mouseClick(waypointTool)
    snooze(0.8)

    # Add waypoints by clicking the map.
    w = float(mapItem.width)
    h = float(mapItem.height)
    offsets = [(0.55, 0.42), (0.63, 0.50), (0.50, 0.60), (0.42, 0.50), (0.60, 0.62)]
    for fx, fy in offsets[:count]:
        mouseClick(mapItem, builtins.int(w * fx), builtins.int(h * fy), 0, MouseButton.LeftButton)
        snooze(0.8)


@Then("the mission is pending upload")
def step(context):
    upload = waitForObjectExists(names.planToolbar_uploadButton)
    test.compare(upload.enabled, True, "Upload button is enabled")
    test.compare(upload.primary, True, "Upload button signals unsent changes")


@Step("I upload the mission to the vehicle")
def step(context):
    mouseClick(waitForObject(names.planToolbar_uploadButton))


@Then("the mission upload completes")
def step(context):
    upload = waitForObjectExists(names.planToolbar_uploadButton)
    done = _waitFor(lambda: not upload.primary, 20)
    test.verify(done, "Upload button no longer signals unsent changes")


@Step("the vehicle flies the mission to completion")
def step(context):
    resultsPath = _userData(context)["results"]

    def missionResult():
        if os.path.exists(resultsPath):
            try:
                data = json.load(open(resultsPath))
            except (ValueError, OSError):
                return None
            if data and data.get("completed"):
                return data
        return None

    data = _waitFor(missionResult, 90, 1)
    _userData(context)["result_data"] = data
    test.verify(data is not None and data.get("completed"), "Mission flown to completion")
    if data:
        test.compare(len(data["waypoints_reached"]), data["waypoints_total"],
                     "Every mission waypoint was reached")


@Step("the mission results are recorded")
def step(context):
    data = _userData(context).get("result_data")
    test.verify(data is not None, "Mission results are available")
    if data:
        test.log("Mission results: %d/%d waypoints reached in %ss (final %.5f, %.5f)"
                 % (len(data["waypoints_reached"]), data["waypoints_total"],
                    data["duration_s"], data["final_lat"], data["final_lon"]))
