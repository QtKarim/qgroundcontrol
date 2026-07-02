# encoding: UTF-8

from objectmaphelper import *

# Object map for QGroundControl.
#
# QGC's UI is QML. Squish reports QML file-based component types with an
# unstable "_QMLTYPE_<n>" suffix (the number changes between runs), so the
# names below use the stable base type name plus the objectName set in the QML
# sources, anchored to the main window via "container". This combination
# (container + objectName + base type) resolves reliably; objectName alone or
# without a container does not. Plain-Qt types (QQuickLoader, inline Items)
# do not resolve this way -- those are found by walking object.children from
# the main window (see the helpers in shared/steps/steps.py).

# Top level application window (QML ApplicationWindow, id: mainWindow).
mainWindow = {"type": "QQuickApplicationWindow", "unnamed": 1, "visible": 1}

# Main views (src/MainWindow/MainWindow.qml). All of these objects always
# exist; the active one toggles its "visible" property, so these names
# intentionally do not constrain visibility.
flyView = {"container": mainWindow, "objectName": "mainView_fly", "type": "FlyView"}
planView = {"container": mainWindow, "objectName": "mainView_plan", "type": "PlanView"}

# QGC logo button in the active view's toolbar. Opens the view-select dropdown.
# The fly, plan and tool-drawer toolbars each contain a "toolbar_qgcLogo"
# button, so "visible" selects the one in the currently shown toolbar.
toolbar_qgcLogo = {"container": mainWindow, "objectName": "toolbar_qgcLogo", "type": "QGCToolBarButton", "visible": 1}

# View-select dropdown entries (src/Toolbar/SelectViewDropdown.qml).
toolbar_viewFly = {"container": mainWindow, "objectName": "toolbar_viewFly", "type": "SubMenuButton", "visible": 1}
toolbar_viewPlan = {"container": mainWindow, "objectName": "toolbar_viewPlan", "type": "SubMenuButton", "visible": 1}
toolbar_viewAnalyze = {"container": mainWindow, "objectName": "toolbar_viewAnalyze", "type": "SubMenuButton", "visible": 1}
toolbar_viewConfigure = {"container": mainWindow, "objectName": "toolbar_viewConfigure", "type": "SubMenuButton", "visible": 1}
toolbar_viewSettings = {"container": mainWindow, "objectName": "toolbar_viewSettings", "type": "SubMenuButton", "visible": 1}

# Toolbar status and telemetry indicators (src/Toolbar/*.qml). The vehicle
# indicators only exist while a vehicle is connected and publishing the
# matching telemetry.
toolbar_mainStatusIndicator = {"container": mainWindow, "objectName": "toolbar_mainStatusIndicator",
                               "type": "MainStatusIndicator", "visible": 1}
toolbar_flightModeIndicator = {"container": mainWindow, "objectName": "toolbar_flightModeIndicator",
                               "type": "FlightModeIndicator", "visible": 1}
toolbar_gpsIndicator = {"container": mainWindow, "objectName": "toolbar_gpsIndicator",
                        "type": "VehicleGPSIndicator", "visible": 1}
toolbar_batteryIndicator = {"container": mainWindow, "objectName": "toolbar_batteryIndicator",
                            "type": "BatteryIndicator", "visible": 1}

# Popup dialogs (src/QmlControls/QGCPopupDialog.qml). Every QGC popup dialog
# shares these names; at most one popup dialog is open at a time.
popupDialog_title = {"container": mainWindow, "objectName": "popupDialog_title", "type": "QGCLabel", "visible": 1}
popupDialog_acceptButton = {"container": mainWindow, "objectName": "popupDialog_acceptButton",
                            "type": "QGCButton", "visible": 1}
popupDialog_rejectButton = {"container": mainWindow, "objectName": "popupDialog_rejectButton",
                            "type": "QGCButton", "visible": 1}

# Application Settings view (src/QmlControls/AppSettings.qml), shown inside the
# tool drawer. Individual page buttons ("settingsButton_<page name>") and page
# contents ("settingsPage_<name key>") are built on demand in the step
# definitions. (Only objects whose Squish type is a QML component are listed
# here; plain-Qt types like the QQuickLoader content panel do not match
# reliably by type.)
settings_buttonList = {"container": mainWindow, "objectName": "settings_buttonList", "type": "QGCFlickable"}
settings_searchField = {"container": mainWindow, "type": "QGCTextField",
                        "placeholderText": "Search settings...", "visible": 1}

# Plan view (src/PlanView/*.qml).
planView_map = {"container": mainWindow, "objectName": "planView_map", "type": "FlightMap", "visible": 1}
planToolbar_openButton = {"container": mainWindow, "objectName": "planToolbar_openButton",
                          "type": "QGCButton", "visible": 1}
planToolbar_saveButton = {"container": mainWindow, "objectName": "planToolbar_saveButton",
                          "type": "QGCButton", "visible": 1}
planToolbar_uploadButton = {"container": mainWindow, "objectName": "planToolbar_uploadButton",
                            "type": "QGCButton", "visible": 1}
planToolbar_clearButton = {"container": mainWindow, "objectName": "planToolbar_clearButton",
                           "type": "QGCButton", "visible": 1}

# Vehicle configuration view (src/Vehicle/VehicleSetup/VehicleConfigView.qml).
vehicleConfig_summaryButton = {"container": mainWindow, "objectName": "vehicleConfig_summary",
                               "type": "ConfigButton", "visible": 1}

# Comm Links settings page: the "Add New Link" button
# (src/AppSettings/LinkConfigurationManager.qml).
commLinks_addButton = {"container": mainWindow, "type": "QGCButton", "text": "Add", "visible": 1}

# Parameter editor search field (src/QmlControls/ParameterEditor.qml).
parameterEditor_searchField = {"container": mainWindow, "type": "QGCTextField",
                               "placeholderText": "Search", "visible": 1}


def settingsPageButton(pageName):
    """Button for a settings page in the settings drawer's page list
    (src/QmlControls/AppSettings.qml: "settingsButton_" + nameKey, where the
    nameKey is the page name, spaces included)."""
    return {"container": mainWindow, "objectName": "settingsButton_" + pageName,
            "type": "SettingsButton", "visible": 1}


def analyzePageButton(title):
    """Button for a page in the Analyze view's page list
    (src/AnalyzeView/AnalyzeView.qml; identified by its title text)."""
    return {"container": mainWindow, "type": "SubMenuButton", "text": title, "visible": 1}


def labelledFactComboBox(label):
    """A LabelledFactComboBox row identified by its label text (unique within
    a settings page). The clickable FactComboBox sits inside it."""
    row = {"container": mainWindow, "type": "LabelledFactComboBox", "label": label, "visible": 1}
    return {"container": row, "type": "FactComboBox", "visible": 1}


def labelledComboBox(label):
    """A LabelledComboBox row identified by its label text. The clickable
    QGCComboBox sits inside it."""
    row = {"container": mainWindow, "type": "LabelledComboBox", "label": label, "visible": 1}
    return {"container": row, "type": "QGCComboBox", "visible": 1}
