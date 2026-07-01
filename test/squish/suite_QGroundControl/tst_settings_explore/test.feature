Feature: Settings page exploration
    As a QGroundControl operator
    I want to open each of the application settings pages
    So that I can confirm every settings page is reachable and selectable

    Scenario Outline: Each settings page can be opened
        Given QGroundControl is running
        When I open the Application Settings view
        Then the settings page list is shown
        When I open the "<page>" settings page
        Then the "<page>" settings page is selected

        Examples:
            | page           |
            | Fly View       |
            | Plan View      |
            | ADSB Server    |
            | App Logging    |
            | App Log Viewer |
            | Maps           |
            | Remote ID      |
            | Telemetry      |
            | Help           |
