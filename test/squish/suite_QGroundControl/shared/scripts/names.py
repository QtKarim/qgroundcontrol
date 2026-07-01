# encoding: UTF-8

from objectmaphelper import *

# Object map for QGroundControl.
#
# QGC's UI is QML. Squish reports QML file-based component types with an
# unstable "_QMLTYPE_<n>" suffix (the number changes between runs), so the
# names below use the stable base type name plus the objectName set in the QML
# sources, anchored to the main window via "container". This combination
# (container + objectName + base type) resolves reliably; objectName alone or
# without a container does not.

# Top level application window (QML ApplicationWindow, id: mainWindow).
mainWindow = {"type": "QQuickApplicationWindow", "unnamed": 1, "visible": 1}

# Main views (src/MainWindow/MainWindow.qml). Both objects always exist; the
# active one toggles its "visible" property, so these names intentionally do
# not constrain visibility.
flyView = {"container": mainWindow, "objectName": "mainView_fly", "type": "FlyView"}
planView = {"container": mainWindow, "objectName": "mainView_plan", "type": "PlanView"}

# QGC logo button in the active view's toolbar. Opens the view-select dropdown.
# The fly, plan and tool-drawer toolbars each contain a "toolbar_qgcLogo"
# button, so "visible" selects the one in the currently shown toolbar.
toolbar_qgcLogo = {"container": mainWindow, "objectName": "toolbar_qgcLogo", "type": "QGCToolBarButton", "visible": 1}

# View-select dropdown entries (src/Toolbar/SelectViewDropdown.qml).
toolbar_viewFly = {"container": mainWindow, "objectName": "toolbar_viewFly", "type": "SubMenuButton", "visible": 1}
toolbar_viewPlan = {"container": mainWindow, "objectName": "toolbar_viewPlan", "type": "SubMenuButton", "visible": 1}

# Application Settings view (src/QmlControls/AppSettings.qml), shown inside the
# tool drawer. Individual page buttons ("settingsButton_<page name>") are built
# on demand in the step definitions. (Only objects whose Squish type is a QML
# component are listed here; plain-Qt types like the QQuickLoader content panel
# do not match reliably by type.)
settings_buttonList = {"container": mainWindow, "objectName": "settings_buttonList", "type": "QGCFlickable"}
