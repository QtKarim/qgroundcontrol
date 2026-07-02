Feature: Analyze tools
    As a QGroundControl operator
    I want to open the analyze tools
    So that I can inspect logs and live MAVLink traffic

    Scenario: Analyze pages without a vehicle
        Given QGroundControl is running
        When I open the Analyze view
        Then the analyze page list offers "Log Viewer"
        And the analyze page list offers "GeoTag Images"
        And the analyze page list offers "MAVLink Console"
        And the analyze page list offers "MAVLink Inspector"
        And the analyze page list offers "Vibration"
        When I open the "MAVLink Inspector" analyze page
        Then the analyze panel reports that a vehicle is required

    Scenario: MAVLink inspector shows live traffic from a vehicle
        Given a simulated vehicle is connected
        When I open the Analyze view
        And I open the "MAVLink Inspector" analyze page
        Then the MAVLink inspector lists the "HEARTBEAT" message
        And the MAVLink inspector lists the "GPS_RAW_INT" message
        When I attach an application screenshot named "MAVLink inspector"
