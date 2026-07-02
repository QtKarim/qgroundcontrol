Feature: Main view navigation
    As a QGroundControl operator
    I want to switch between the Fly and Plan views
    So that I can access flight and mission-planning functionality

    Scenario: Switch between the Fly and Plan views
        Given QGroundControl is running
        Then the "Fly" view is visible
        And the toolbar status is "Disconnected - Click to manually connect"
        When I open the view-select dropdown
        Then the view-select dropdown offers all application views
        When I select the "Plan" view
        Then the "Plan" view is visible
        And the "Fly" view is hidden
        When I attach an application screenshot named "Plan view"
        And I open the view-select dropdown
        And I select the "Fly" view
        Then the "Fly" view is visible
        And the "Plan" view is hidden
        When I attach an application screenshot named "Fly view"

    Scenario: Plan view offers the mission file actions
        Given QGroundControl is running
        When I open the view-select dropdown
        And I select the "Plan" view
        Then the "Plan" view is visible
        And the plan toolbar offers the mission file actions
