Feature: Settings edits persist
    As a QGroundControl operator
    I want settings changes to apply immediately and survive a restart
    So that my preferences are retained between sessions

    Scenario: First-run setup prompt appears on a fresh profile
        Given QGroundControl is launched with clean settings
        Then a first-run setup prompt is shown
        When I accept the first-run prompts
        Then no popup dialog remains open
        And the "Fly" view is visible

    Scenario: Changing the distance units persists across a restart
        Given QGroundControl is running
        When I open the Application Settings view
        And I open the "General" settings page
        And I open the "Units" settings section entry
        And I toggle the horizontal distance units
        Then the horizontal distance units show the toggled value
        When I restart QGroundControl
        And I open the Application Settings view
        And I open the "General" settings page
        And I open the "Units" settings section entry
        Then the horizontal distance units still show the toggled value
        When I restore the horizontal distance units
