#!/usr/bin/python3
# Copyright (C) 2026 SUSE LLC
"""Define classes and functions to handle results in HAWK GUI test"""

import time
import json


class ResultSet:
    '''
    Class for handling results data in Hawk GUI test
    '''
    def __init__(self):
        '''
        Constructor function to initialize mandatory data for results_set
        '''
        self.start_time = time.time()
        self.results_set = {'tests': [], 'info': {}, 'summary': {}}
        # set initial values for self.results_set['info']
        self.results_set['info']['timestamp'] = time.time()
        with open('/etc/os-release', encoding="utf-8") as file:
            lines = file.read().splitlines()
        osrel = {k: v[1:-1] for (k, v) in [line.split('=') for line in lines if '=' in line]}
        self.results_set['info']['distro'] = osrel['PRETTY_NAME']
        self.results_set['info']['results_file'] = 'hawk_test.results'
        # set initial values for self.results_set['summary']
        self.results_set['summary']['duration'] = 0
        self.results_set['summary']['passed'] = 0
        self.results_set['summary']['num_tests'] = 0

    def logresults(self, filename):
        '''
        Write results with json format converted from dict
        Args:
            filename (str): filename for storing results
        '''
        with open(filename, "w", encoding="utf-8") as resfh:
            resfh.write(json.dumps(self.results_set))

    def set_test_status(self, testname, status):
        '''
        Store result data: status, duration and timestamp
        Args:
            testname (str): test case name
            status (str):   passed, failed, skipped
        Raises:
            ValueError: status cannot match requirement
        '''
        if status not in ['passed', 'failed', 'skipped']:
            raise ValueError('test status must be passed, failed or skipped')
        tests = self.results_set['tests']
        result = next((test for test in tests if test['name'] == testname), None)
        if result is None:
            result = {'name': testname, 'test_index': 0}
            tests.append(result)
        result['outcome'] = status
        self.results_set['summary']['passed'] = sum(test['outcome'] == 'passed' for test in tests)
        self.results_set['summary']['num_tests'] = sum(test['outcome'] != 'skipped' for test in tests)
        self.results_set['summary']['duration'] = time.time() - self.start_time
        self.results_set['info']['timestamp'] = time.time()

    def get_failed_tests_total(self):
        '''
        Returns (str):
            The number of failed tests
        '''
        return self.results_set['summary']['num_tests'] - self.results_set['summary']['passed']
