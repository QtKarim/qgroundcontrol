Feature: Visual checks
    As a QGroundControl operator
    I want the application chrome to render consistently in every view
    So that visual regressions are caught early

    Scenario: The QGC logo is rendered in every view toolbar
        Given QGroundControl is running
        When I capture the toolbar logo as an image template
        Then the QGC logo image is present on screen
        When I open the view-select dropdown
        And I select the "Plan" view
        Then the "Plan" view is visible
        When I capture the toolbar logo as an image template
        Then the QGC logo image is present on screen
        When I attach an application screenshot named "Plan view toolbar"
        And I open the Application Settings view
        Then the settings page list is shown
        And the QGC logo image is present on screen
        When I attach an application screenshot named "Settings view"
