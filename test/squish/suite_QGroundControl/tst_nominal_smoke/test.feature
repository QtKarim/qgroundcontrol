Feature: Main view navigation
    As a QGroundControl operator
    I want to switch between the Fly and Plan views
    So that I can access flight and mission-planning functionality

    Scenario: Switch between the Fly and Plan views
        Given QGroundControl is running
        Then the "Fly" view is visible
        When I open the view-select dropdown
        And I select the "Plan" view
        Then the "Plan" view is visible
        And the "Fly" view is hidden
        When I open the view-select dropdown
        And I select the "Fly" view
        Then the "Fly" view is visible
        And the "Plan" view is hidden
