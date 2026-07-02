Feature: Vehicle toolbar indicators
    As a QGroundControl operator
    I want the toolbar to reflect the connected vehicle's telemetry
    So that I can monitor the vehicle state at a glance

    Scenario: Telemetry indicators for a connected vehicle
        Given a simulated vehicle is connected
        Then the toolbar status becomes "Ready"
        And the flight mode indicator is shown
        And the GPS indicator shows "14" satellites
        And the battery indicator shows "87%"
        When I attach an application screenshot named "Connected vehicle toolbar"
        And I open the flight mode indicator drawer
        Then the indicator drawer is open
        When I attach an application screenshot named "Flight mode indicator drawer"
        And I close the indicator drawer
        Then no popup dialog remains open
