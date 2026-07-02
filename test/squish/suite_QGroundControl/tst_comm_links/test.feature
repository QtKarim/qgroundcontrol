Feature: Comm link management
    As a QGroundControl operator
    I want to create and remove communication links
    So that I can manage how QGroundControl connects to vehicles

    Scenario: Add and remove a UDP comm link
        Given QGroundControl is running
        When I open the Application Settings view
        And I open the "Comm Links" settings page
        Then the "Comm Links" settings page content is loaded
        When I add a UDP comm link named "Squish UDP Link"
        Then the comm link "Squish UDP Link" is listed
        When I attach an application screenshot named "Comm link added"
        And I delete the comm link "Squish UDP Link"
        Then the comm link "Squish UDP Link" is not listed
