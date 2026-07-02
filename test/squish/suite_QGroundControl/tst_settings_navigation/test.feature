Feature: Application settings navigation
    As a QGroundControl operator
    I want to open Application Settings and move between settings pages
    So that I can review and change application configuration

    Scenario: Open settings and navigate between pages
        Given QGroundControl is running
        When I open the Application Settings view
        Then the settings page list is shown
        And the "General" settings page content is loaded
        When I capture a settings object snapshot
        And I open the "General" settings page
        Then the "General" settings page is selected
        When I open the "Comm Links" settings page
        Then the "Comm Links" settings page is selected
        And the "Comm Links" settings page content is loaded
        And the "General" settings page is not selected

    Scenario: Filter the settings pages with the search field
        Given QGroundControl is running
        When I open the Application Settings view
        And I search the settings for "units"
        Then the "General" settings page button is visible
        And the "Help" settings page button is hidden
        When I clear the settings search
        Then the "Help" settings page button is visible

    Scenario: Navigate to a settings section
        Given QGroundControl is running
        When I open the Application Settings view
        And I open the "General" settings page
        Then the "Units" settings section entry is listed
        When I open the "Units" settings section entry
        Then the "Units" settings group is shown
        And the "Vehicle Preferences" settings group is hidden
        When I attach an application screenshot named "General settings, Units section"
