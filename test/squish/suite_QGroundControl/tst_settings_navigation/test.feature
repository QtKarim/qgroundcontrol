Feature: Application settings navigation
    As a QGroundControl operator
    I want to open Application Settings and move between settings pages
    So that I can review and change application configuration

    Scenario: Open settings and navigate between pages
        Given QGroundControl is running
        When I open the Application Settings view
        Then the settings page list is shown
        When I capture a settings object snapshot
        And I open the "General" settings page
        Then the "General" settings page is selected
        When I open the "Comm Links" settings page
        Then the "Comm Links" settings page is selected
        And the "General" settings page is not selected
