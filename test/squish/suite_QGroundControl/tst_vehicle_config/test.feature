Feature: Vehicle configuration
    As a QGroundControl operator
    I want to open the vehicle configuration view for a connected vehicle
    So that I can review its setup and parameters

    Scenario: Vehicle summary and parameter editor
        Given a simulated vehicle is connected
        When I open the Vehicle Configuration view
        Then the vehicle summary panel is selected
        When I open the vehicle parameters panel
        Then the parameter "BAT_N_CELLS" is listed
        When I search the parameters for "SYS_AUTO"
        Then the parameter "SYS_AUTOSTART" is listed
        And the parameter "BAT_N_CELLS" is not listed
        When I attach an application screenshot named "Parameter editor"
