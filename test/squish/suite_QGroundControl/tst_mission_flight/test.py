# -*- coding: utf-8 -*-

# BDD runner for the QGroundControl mission-flight test.
# Step definitions live in ../shared/steps; the scenarios are in test.feature.
#
# This case drives the MAVLink vehicle simulator in test/squish/tools/fake_vehicle.py.
# Provide a pymavlink-capable interpreter via the QGC_FAKE_VEHICLE_PYTHON env var
# (defaults to "python3"), e.g.:
#   squishrunner ... --testcase tst_mission_flight \
#       --envvar QGC_FAKE_VEHICLE_PYTHON=/path/to/python
#
# AUT registration (run once on the machine executing the test):
#   squishserver --config addAUT QGroundControl <path>/QGroundControl.app/Contents/MacOS

source(findFile('scripts', 'python/bdd.py'))

setupHooks('../shared/scripts/bdd_hooks.py')
collectStepDefinitions('./steps', '../shared/steps')


def main():
    testSettings.throwOnFailure = True
    runFeatureFile('test.feature')
