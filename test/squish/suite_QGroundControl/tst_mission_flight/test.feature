Feature: Mission flight
    As a QGroundControl operator
    I want to plan a mission, upload it to a vehicle and fly it
    So that I can verify the end-to-end mission workflow without real hardware

    Scenario: Plan, upload and fly a mission
        Given a simulated vehicle is connected
        When I plan a mission with a takeoff and "3" waypoints
        And I upload the mission to the vehicle
        Then the vehicle flies the mission to completion
        And the mission results are recorded
