Feature: Mission flight
    As a QGroundControl operator
    I want to plan a mission, upload it to a vehicle and fly it
    So that I can verify the end-to-end mission workflow without real hardware

    Scenario: Plan, upload and fly a mission
        Given a simulated vehicle is connected
        Then the toolbar status becomes "Ready"
        And the GPS indicator shows "14" satellites
        When I plan a mission with a takeoff and "3" waypoints
        Then the mission is pending upload
        When I attach an application screenshot named "Planned mission"
        And I upload the mission to the vehicle
        Then the mission upload completes
        When I open the view-select dropdown
        And I select the "Fly" view
        Then the toolbar status becomes one of "Armed, Flying"
        And the vehicle flies the mission to completion
        And the mission results are recorded
        When I attach an application screenshot named "Mission complete"
