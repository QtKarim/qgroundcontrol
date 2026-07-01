# -*- coding: utf-8 -*-

# BDD runner for the QGroundControl settings-navigation smoke test.
# Step definitions live in ../shared/steps; the scenarios are in test.feature.
#
# AUT registration (run once on the machine executing the test):
#   squishserver --config addAUT QGroundControl \
#       <path>/QGroundControl.app/Contents/MacOS

source(findFile('scripts', 'python/bdd.py'))

setupHooks('../shared/scripts/bdd_hooks.py')
collectStepDefinitions('./steps', '../shared/steps')


def main():
    testSettings.throwOnFailure = True
    runFeatureFile('test.feature')
