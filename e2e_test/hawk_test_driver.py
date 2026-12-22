#!/usr/bin/python3
# Copyright (C) 2026 SUSE LLC
"""Define Selenium driver related functions and classes to test the HAWK GUI"""

import ipaddress
import shlex
import xml.etree.ElementTree as ET
import time
from packaging.version import Version

from selenium import webdriver
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.common.exceptions import ElementNotInteractableException
from selenium.webdriver.support.ui import Select, WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from hawk_test_ssh import HawkTestSSH


BIG_TIMEOUT = 6
# Initialized once by hawk_test.main before running tests.
NODE_NAME = ""


# Error messages
class Error:
    MAINT_TOGGLE_ERR = "Could not find Switch to Maintenance toggle button for node"
    PRIMITIVE_TARGET_ROLE_ERR = "Couldn't find value [Started] for primitive target-role"
    FENCING_ERR = "Couldn't find fencing-sbd|stonith-sbd menu to place it in maintenance mode"
    COOL_PRIMITIVE_ERR = "Couldn't find cool_primitive menu to edit"
    DUM_PRIMITIVE_ERR = "Couldn't find dum_primitive menu to edit"
    DUMMY_PRIMITIVE_ERR = "Couldn't find dummy_primitive menu to edit"
    FENCING_ERR_OFF = "Could not find Disable Maintenance Mode button for fencing-sbd|stonith-sbd"
    CRM_CONFIG_ADVANCED_ATTRIBUTES = "crm_config dropdown box shows the advanced attributes, but shouldn't"


# XPATH constants
class Xpath:
    DUMMY_OPT_LIST = '//option[contains(@value, "Dummy")]'
    CLICK_OK_SUBMIT = '//*[@id="modal"]/div/div/form/div[3]/input'
    CLONE_CHILD = '//select[contains(@data-help-filter, ".row.resource") and contains(@name, "clone[child]")]'
    CLONE_DATA_HELP_FILTER = '//a[contains(@data-help-filter, ".clone")]'
    COMMIT_BTN_DANGER = '//button[contains(@class, "btn-danger") and contains(@class, "commit")]'
    DISMISS_MODAL = '//*[@id="modal"]/div/div/div[3]/button | //*[@id="modal-popup"]/div/div[3]/button' # modal-popup --> Go-hawk
    STOP_PRIMITIVE_FORMAT = '//*[@id="resources"]//table/tbody/tr[{}]/td[6]/div/a[1]'
    DROP_DOWN_FORMAT = '//*[@id="resources"]//table/tbody/tr[{}]/td[6]/div/div'
    DROP_DOWN_FORMAT_NEW = '//*[@id="resources"]/table/tbody/tr[{}]/td[6]/div/div'
    EDIT_MONITOR_TIMEOUT = '//*[@id="oplist"]/fieldset/div/div[1]/div[3]/div[2]/div/div/a[1]'
    EDIT_START_TIMEOUT = '//*[@id="oplist"]/fieldset/div/div[1]/div[1]/div[2]/div/div/a[1]'
    EDIT_STOP_TIMEOUT = '//*[@id="oplist"]/fieldset/div/div[1]/div[2]/div[2]/div/div/a[1]'
    GENERATE_REPORT = '//*[@id="generate"]/form/div/div[2]/button'
    GROUP_DATA_FILTER = '//a[contains(@data-help-filter, ".group")]'
    HREF_ALERTS = '//a[contains(@href, "#alerts")]'
    HREF_CONFIGURATION = '//a[contains(@href, "#configurationMenu")]'
    HREF_CONFIG_EDIT = '//a[contains(@href, "config/edit")]'
    HREF_CRM_CONFIG_EDIT = '//a[contains(@href, "crm_config/edit")]'
    HREF_CRM_CONFIG_FENCE_REACTION = '//option[contains(@value, "fence-reaction")]'
    HREF_CRM_CONFIG_NO_QUORUM_POLICY = '//option[contains(@value, "no-quorum-policy")]'
    HREF_CRM_CONFIG_FENCING_ACTION = '//option[contains(@value, "stonith-action")]'
    HREF_CRM_CONFIG_NODE_HEALTH_STRATEGY = '//option[contains(@value, "node-health-strategy")]'
    HREF_CRM_CONFIG_NODE_PLACEMENT_STRATEGY = '//option[contains(@value, "placement-strategy")]'
    HREF_CONSTRAINTS = '//a[contains(@href, "#constraints")]'
    HREF_DASHBOARD = '//a[contains(@href, "/dashboard")]'
    HREF_DELETE_FORMAT = (
        '//a[substring(@href, string-length(@href) - string-length("/{0}") + 1) = "/{0}"'
        ' and contains(@title, "Delete")]'
    )
    HREF_FENCING = '//a[contains(@href, "#fencing")]'
    HREF_NODES = '//a[contains(@href, "#nodes")]'
    HREF_REPORTS = '//a[contains(@href, "/reports")]'
    HREF_TAGS = '//a[contains(@href, "#tags")]'
    MODAL_MONITOR_TIMEOUT = '//*[@id="modal"]/div/div/form/div[2]/fieldset/div/div[1]/div'
    MODAL_STOP = '//*[@id="modal"]/div/div/form/div[2]/fieldset/div//div/div/select[@name="temp_op"]/option[6]'
    MODAL_TIMEOUT = '//*[@id="modal"]/div/div/form/div[2]/fieldset/div/div[1]/div/div'
    NODE_DETAILS = '//*[@id="nodes"]//table/tbody/tr[1]/td[5]/div/a[2]'
    NODE_MAINT = '//a[(contains(@href, "maintenance") or contains(@class, "maintenance")) and contains(@title, "Switch to maintenance")]'
    NODE_READY = '//a[(contains(@href, "ready") or contains(@class, "maintenance")) and contains(@title, "Switch to ready")]'
    OCF_OPT_LIST = '//option[contains(@value, "ocf")]'
    OPERATIONS = '//*[@id="nodes"]//table/tbody/tr[1]/td[5]/div/div/button'
    OPT_FENCING = '//option[contains(@value, "fencing-sbd") or contains(@value, "stonith-sbd")]'
    RESOURCES_TYPES = '//a[contains(@href, "resources/types")]'
    RSC_OK_SUBMIT = '//*[@name="submit"]'
    RSC_ROWS = '//*[@id="resources"]/div[1]/div[2]/div[2]/table/tbody/tr'
    RSC_ROWS_NEW = '//*[@id="resources"]/table/tbody/tr'
    FENCING_CHKBOX = '//input[contains(@type, "checkbox") and (contains(@value, "fencing-sbd") or contains(@value, "stonith-sbd"))]'
    FENCING_MAINT_OFF = '//a[(contains(@href, "fencing-sbd") or contains(@href, "stonith-sbd")) and contains(@title, "Disable Maintenance Mode") or @id="maintenance_off"]'
    FENCING_MAINT_ON = '//a[contains(@href, "fencing-sbd/maintenance_on") or contains(@href, "stonith-sbd/maintenance_on")]'
    FENCING_MAINT_ON_NEW = '//a[@id="maintenance_on"]'
    COOL_PRIMITIVE_EDIT = '//a[contains(@href, "cool_primitive/edit")]'
    DUM_PRIMITIVE_EDIT = '//a[contains(@href, "dum_primitive/edit")]'
    DUMMY_PRIMITIVE_EDIT = '//a[contains(@href, "dummy_primitive/edit")]'
    TARGET_ROLE_FORMAT = '//select[contains(@class, "form-control") and contains(@name, "{}[meta][target-role]")]'
    TARGET_ROLE_STARTED = '//option[contains(@value, "tarted")]'
    WIZARDS_BASIC = '//span[contains(@href, "basic")]'
    WIZARDS_DATABASE = '//span[contains(@href, "database")]'
    WIZARDS_FENCING = '//span[contains(@href, "fencing")]'
    WIZARDS_FILESYSTEM = '//span[contains(@href, "file_system")]'
    WIZARDS_NFS = '//span[contains(@href, "nfs")]'
    WIZARDS_SAP = '//span[contains(@href, "sap")]'
    WIZARDS_SERVER = '//span[contains(@href, "server")]'
    WIZARDS_SYSTEM_MANAGEMENT = '//span[contains(@href, "system_management")]'

# Move out long strings just to make the code neater
class LongLiterals:
    RSC_DEFAULT_ATTRIBUTES='allow-migrate\nallow-unhealthy-nodes\ncontainer-attribute-target\ncritical\ndescription\ninterval-origin\n\
failure-timeout\nis-managed\nmaintenance\nmigration-threshold\nmultiple-active\npriority\nprovides\nremote-addr\nremote-connect-timeout\n\
remote-node\nremote-port\nrequires\nresource-stickiness\nrestart-type\ntarget-role'
    OP_DEFAULT_ATTRIBUTES='timeout\nrecord-pending\ndescription\nenabled\ninterval\ninterval-origin\non-fail\nrequires\nrole\nstart-delay'
    CRM_CONFIG_ATTRIBUTES='batch-limit\ncluster-delay\ncluster-ipc-limit\ncluster-name\ncluster-recheck-interval\nconcurrent-fencing\n\
dc-deadtime\nenable-acl\nenable-startup-probes\nfence-reaction\nload-threshold\nmaintenance-mode\nmigration-limit\nno-quorum-policy\n\
node-action-limit\nnode-health-base\nnode-health-green\nnode-health-red\nnode-health-strategy\nnode-health-yellow\nnode-pending-timeout\n\
pe-error-series-max\npe-input-series-max\npe-warn-series-max\nplacement-strategy\npriority-fencing-delay\nremove-after-stop\nshutdown-lock\n\
shutdown-lock-limit\nstart-failure-is-fatal\nstonith-action\nstonith-max-attempts\nstonith-timeout\nstonith-watchdog-timeout\nstop-all-resources\n\
stop-orphan-actions\nstop-orphan-resources\nsymmetric-cluster'


class HawkTestDriver:
    '''
    Hawk Test driver main class
    '''
    def __init__(self, addr='localhost', port='7630', browser='firefox', headless=False, version='15.5'):
        '''
        Constructor function to initialize parameters
        Args:
            addr (str):           target hostname, default is localhost
            port (str):           port number, default is 7630
            browser (str):        browser for testing, default is firefox
            headless (boolean):   headless mode, default is False
            version (str):        OS version, default is 15.5
        '''
        self.addr = addr
        self.port = port
        self.driver = None
        self.test_version = version
        self.test_status = True
        self.headless = headless
        self.browser = browser
        if browser == 'firefox':
            self.timeout_scale = 2.5
        else:
            self.timeout_scale = 1

    def _connect(self):
        """
        Private method: initialize webdriver based on browser type
        Returns:
            Instance of webdriver
        """
        if self.browser in ["chrome", "chromium"]:
            options = webdriver.ChromeOptions()
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-gpu")
            if self.headless:
                options.add_argument("--headless=new")
            options.add_argument("--disable-dev-shm-usage")
            self.driver = webdriver.Chrome(options=options)
        else:
            # Set geckodriver path to avoid Seleniums automatic lookup feature
            # And raise error: Problem reading geckodriver versions
            service = webdriver.FirefoxService(executable_path="/usr/local/bin/geckodriver")
            options = webdriver.FirefoxOptions()
            options.set_capability("acceptInsecureCerts", True)
            if self.headless:
                options.add_argument("-headless")
            self.driver = webdriver.Firefox(options=options,service=service)

        self.driver.maximize_window()
        return self.driver

    def _close(self):
        '''
        Private method: Send logout action and quit webdriver
        '''
        self.click_on('Logout')
        self.driver.quit()

    @staticmethod
    def set_test_status(results, testname, status):
        '''
        Static method: set test status
        Args:
            testname (str): test name
            status (str): status
        '''
        results.set_test_status(testname, status)

    def _do_login(self):
        '''
        Private method: handle login action
        Returns:
            boolean: True or False
        '''
        mainlink = f'https://{self.addr}:{self.port}'
        self.driver.get(mainlink)
        elem = self.find_element(By.NAME, "session[username]")
        if not elem:
            print("ERROR: couldn't find element [session[username]]. Cannot login")
            self.driver.quit()
            return False
        elem.send_keys("hacluster")
        elem = self.find_element(By.NAME, "session[password]")
        if not elem:
            print("ERROR: Couldn't find element [session[password]]. Cannot login")
            self.driver.quit()
            return False
        elem.send_keys("linux")
        elem.send_keys(Keys.RETURN)
        return True

    def click_if_major_version(self, version_to_check, text):
        '''
        Clicks on element identified by clicker if major version from the test is greater or
        equal than the version to check
        Args:
           version_to_check (str): version
           text (str): target text and click it
        '''
        if Version(self.test_version) >= Version(version_to_check):
            elem = self.find_element(By.XPATH, f"//*[normalize-space(.)='{text.capitalize()}']")
            elem.click()

    def click_on(self, text):
        '''
        Internal support function click_on partial link test. Sets test_status to False on failure
        Args:
            text (str): target text
        Returns:
            boolean: True or False
        Raises:
            ElementNotInteractableException
        '''
        print(f"INFO: Main page. Click on {text}")
        elem = self.find_element(By.PARTIAL_LINK_TEXT, text)
        if not elem:
            print(f"ERROR: Couldn't find element '{text}'")
            self.test_status = False
            return False
        try:
            elem.click()
        except ElementNotInteractableException:
            # Element is obscured. Wait and click again
            time.sleep(2 * self.timeout_scale)
            elem.click()
        time.sleep(self.timeout_scale)
        return True

    def find_element(self, bywhat, texto, tout=60):
        '''
        Function to find element
        Args:
            bywhat (str): 'By.' elements
            texto  (str):  element name
            tout   (int):  timeout number, default is 60
        Returns:
            boolean: False for failure or element if found
        Raises:
            TimeoutException
        '''
        try:
            elem = WebDriverWait(self.driver,
                                 tout).until(EC.presence_of_element_located((bywhat, texto)))
        except TimeoutException:
            print(f"INFO: {tout} seconds timeout while looking for element [{texto}] by [{bywhat}]")
            return False
        return elem

    def verify_success(self):
        '''
        Function to find alert-success element on the UI
        Returns:
            boolean: True if found
        '''
        elem = self.find_element(By.CLASS_NAME, 'alert-success', 60 * self.timeout_scale)
        if not elem:
            elem = self.find_element(By.PARTIAL_LINK_TEXT, 'Rename', 5)
            if not elem:
                return False
        return True

    def fill_value(self, field, tout):
        '''
        Function to find an input element in the UI by its field name, and fill in a value
        Args:
            field (str) : target field
            tout  (str) : text to input
        Returns:
            None
        '''
        elem = self.find_element(By.NAME, field)
        if not elem:
            print(f"ERROR: couldn't find element [{field}].")
            return
        elem.clear()
        elem.send_keys(f"{tout}")

    def submit_operation_params(self, errmsg):
        '''
        Function to submit and click OK
        Args:
            errmsg (str) : error message if element is not found
        '''
        self.check_and_click_by_xpath(errmsg, [Xpath.CLICK_OK_SUBMIT])

    def check_edit_conf(self):
        """Open Edit Configuration, expanding its menu only when needed."""
        print("INFO: Check edit configuration")
        try:
            wait = WebDriverWait(self.driver, 60 * self.timeout_scale)
            if Version(self.test_version) >= Version("15"):
                edit_conf = wait.until(EC.presence_of_element_located(
                    (By.XPATH, Xpath.HREF_CONFIG_EDIT)))
                if not edit_conf.is_displayed():
                    configuration = wait.until(EC.element_to_be_clickable(
                        (By.XPATH, Xpath.HREF_CONFIGURATION)))
                    configuration.click()
            edit_conf = wait.until(EC.element_to_be_clickable(
                (By.XPATH, Xpath.HREF_CONFIG_EDIT)))
            edit_conf.click()
        except TimeoutException:
            print("ERROR: Couldn't open Edit Configuration")
            self.test_status = False

    def check_and_click_by_xpath(self, errmsg, xpath_exps):
        '''
        Internal support function to find element(s) by xpath and click them
        Sets test_status to False on failure.
        Args:
           errmsg (str): error message
           xpath_exps (str): xpath expression
        Returns:
           None
        '''
        for xpath in xpath_exps:
            time.sleep(1)
            elem = self.find_element(By.XPATH, xpath)
            if not elem:
                print(f"ERROR: Couldn't find element by xpath [{xpath}] {errmsg}")
                self.test_status = False
                return
            try:
                elem.click()
            except ElementNotInteractableException:
                # Element is obscured. Wait and click again
                time.sleep(10 * self.timeout_scale)
                elem.click()

    # Generic function to perform the tests
    def test(self, testname, results, *extra):
        '''
        Main test caller. This is essentially a wrapper to call each specific test.
        Each test performs different actions, but this function will wrap around
        them to perform common actions which are required by all tests such
        as connecting to the webUI, authenticating, setting the test result and
        disconnecting from the UI.
        Args:
            testname (str): test name
            results :       result object
            *extra  :       extra parameters required by
                            some of the specific tests which this function calls
        '''
        results.set_test_status(testname, 'failed')
        self.test_status = True    # Clear internal test status before testing
        self._connect()
        if self._do_login():
            time.sleep(5)
            if getattr(self, testname)(*extra):
                self.set_test_status(results, testname, 'passed')
            else:
                self.set_test_status(results, testname, 'failed')
                self.driver.save_screenshot(f'{testname}.png')
        self._close()

    def _enter_batch_mode(self):
        """Enter batch mode through the navbar switch."""
        self.check_and_click_by_xpath("Cannot enter batch mode", [
            '//a[@href="/cib/hacluster?init_cib=true"]'
        ])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.ID, 'btn-show-batch')))
        except TimeoutException:
            print("ERROR: Batch mode did not open")
            return False
        return True

    def _review_and_apply_batch(self, expected_change):
        """Check Show for the expected change and apply the batch through its dialog."""
        self.check_and_click_by_xpath("Cannot show batch changes", ['//*[@id="btn-show-batch"]'])
        if not self.test_status:
            return False
        stage = "loading the Show diff"
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                lambda driver: driver.find_element(By.CSS_SELECTOR, '.batch-show-dialog .batch-diff-data')
                if expected_change in driver.find_element(
                    By.CSS_SELECTOR, '.batch-show-dialog .batch-diff-data').text else False)
            self.check_and_click_by_xpath("Cannot close Show and apply the batch", [
                '//div[contains(@class, "batch-show-dialog")]//button[contains(@class, "cancel")]',
                '//*[@id="btn-apply-batch"]'
            ])
            if not self.test_status:
                return False
            stage = "confirming Apply in the dialog"
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.XPATH,
                    '//div[contains(@class, "modal-footer")]/button[contains(@class, "commit") and normalize-space(.)="Apply"]'))).click()
            stage = "returning to the live cluster"
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.url_contains('/cib/live'))

        except TimeoutException:
            print(f"ERROR: Batch change [{expected_change}] timed out while {stage}")
            return False
        return True

    def _apply_batch_maintenance(self, ssh, enabled):
        """Review maintenance in Show, apply it, and verify the live CIB."""
        expected = 'true' if enabled else 'false'
        if not self._review_and_apply_batch('maintenance=' + expected):
            return False
        try:
            def live_maintenance_matches(driver):
                root = ssh.get_cib()
                if root is None:
                    return False
                resource = root.find('.//configuration/resources//primitive[@id="fencing-sbd"]')
                if resource is None:
                    resource = root.find('.//configuration/resources//primitive[@id="stonith-sbd"]')
                if resource is None:
                    return False
                pair = resource.find('./meta_attributes/nvpair[@name="maintenance"]')
                value = pair.get('value', 'false').lower() if pair is not None else 'false'
                return (value in ('true', 'on', 'yes', '1')) == enabled

            stage = "verifying maintenance in the live CIB"
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(live_maintenance_matches)
        except TimeoutException:
            print(f"ERROR: Batch maintenance={expected} timed out while {stage}")
            return False
        print(f"INFO: Batch maintenance={expected} was applied to the live cluster")
        return True

    def monitoring_batch_status_fencing_maintenance_enable(self, ssh):
        """Enable maintenance in batch mode, review Show and apply to live."""
        print("TEST: monitoring_batch_status_fencing_maintenance_enable")
        if not self._enter_batch_mode():
            return False
        if not self.monitoring_status_fencing_maintenance_enable():
            return False
        return self._apply_batch_maintenance(ssh, True)

    def monitoring_batch_status_fencing_maintenance_disable(self, ssh):
        """Disable maintenance in batch mode, review Show and apply to live."""
        print("TEST: monitoring_batch_status_fencing_maintenance_disable")
        if not self._enter_batch_mode():
            return False
        if not self.monitoring_status_fencing_maintenance_disable():
            return False
        return self._apply_batch_maintenance(ssh, False)

    def _apply_batch_node_utilization(self, ssh, present):
        """Apply the staged utilization change and verify it on the live node."""
        if not self._review_and_apply_batch('foo=bar'):
            return False

        def live_utilization_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            current = next((item for item in root.findall('./configuration/nodes/node')
                            if item.get('uname') == NODE_NAME), None)
            if current is None:
                return False
            pair = current.find('./utilization/nvpair[@name="foo"]')
            return pair is not None and pair.get('value') == 'bar' if present else pair is None

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(live_utilization_matches)
        except TimeoutException:
            print("ERROR: Batch utilization change was not applied to the live node")
            return False
        print("INFO: Batch utilization change was applied to the live node")
        return True

    def monitoring_batch_status_node_utilization_add(self, ssh):
        """Add foo=bar to the node in batch mode, review Show and apply to live."""
        print("TEST: monitoring_batch_status_node_utilization_add")
        if not self._enter_batch_mode():
            return False
        if not self._open_status_node_editor():
            return False
        if not self.driver.current_url.split('?', 1)[0].endswith('/edit') or '/cib/hacluster/nodes/' not in self.driver.current_url:
            print("ERROR: The batch node editor did not open")
            return False
        if not self.find_element(By.ID, 'btn-show-batch'):
            print("ERROR: The node editor is not in batch mode")
            return False
        if not self._node_utilization_add():
            return False
        return self._apply_batch_node_utilization(ssh, True)

    def monitoring_batch_status_node_utilization_delete(self, ssh):
        """Remove foo in batch mode, review Show and apply to live."""
        print("TEST: monitoring_batch_status_node_utilization_delete")
        if not self._enter_batch_mode():
            return False
        if not self._open_status_node_editor():
            return False
        if not self.driver.current_url.split('?', 1)[0].endswith('/edit') or '/cib/hacluster/nodes/' not in self.driver.current_url:
            print("ERROR: The batch node editor did not open")
            return False
        if not self.find_element(By.ID, 'btn-show-batch'):
            print("ERROR: The node editor is not in batch mode")
            return False
        if not self._node_utilization_delete():
            return False
        return self._apply_batch_node_utilization(ssh, False)

    def _apply_batch_node_maintenance(self, ssh, enabled):
        """Review and apply node maintenance, then verify the live node configuration."""
        expected = 'true' if enabled else 'false'
        if not self._review_and_apply_batch('maintenance=' + expected):
            return False

        def live_maintenance_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            current = next((item for item in root.findall('./configuration/nodes/node')
                            if item.get('uname') == NODE_NAME), None)
            if current is None:
                return False
            pair = current.find('./instance_attributes/nvpair[@name="maintenance"]')
            value = pair.get('value', 'false').lower() if pair is not None else 'false'
            return (value in ('true', 'on', 'yes', '1')) == enabled

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(live_maintenance_matches)
        except TimeoutException:
            print(f"ERROR: Batch node maintenance={expected} was not applied to the live node")
            return False
        print(f"INFO: Batch node maintenance={expected} was applied to the live node")
        return True

    def monitoring_batch_status_node_maintenance_enable(self, ssh):
        """Enable node maintenance in batch mode, review Show and apply to live."""
        print("TEST: monitoring_batch_status_node_maintenance_enable")
        if not self._enter_batch_mode():
            return False
        if not self.monitoring_status_node_maintenance_enable():
            return False
        return self._apply_batch_node_maintenance(ssh, True)

    def monitoring_batch_status_node_maintenance_disable(self, ssh):
        """Disable node maintenance in batch mode, review Show and apply to live."""
        print("TEST: monitoring_batch_status_node_maintenance_disable")
        if not self._enter_batch_mode():
            return False
        if not self.monitoring_status_node_maintenance_disable():
            return False
        return self._apply_batch_node_maintenance(ssh, False)

    def _apply_batch_resource(self, ssh, expected_change, resource, present=True, previous=None, resource_type="primitive"):
        """Review and apply a resource change, then verify its IDs in the live CIB."""
        if not self._review_and_apply_batch(expected_change):
            return False

        def live_resource_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            ids = {item.get('id') for item in root.findall(f'./configuration/resources//{resource_type}')}
            return ((resource in ids) == present and (previous is None or previous not in ids))

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(live_resource_matches)
        except TimeoutException:
            print(f"ERROR: Batch change for [{resource}] was not applied to the live CIB")
            return False
        print(f"INFO: Batch change for [{resource}] was applied to the live CIB")
        return True

    def monitoring_batch_resources_primitive_add(self, primitive, ssh):
        """Create the primitive through Add Resource in batch mode and apply it."""
        print(f"TEST: monitoring_batch_resources_primitive_add: Create {primitive}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_resources_primitive_add(primitive):
            return False
        return self._apply_batch_resource(ssh, '+primitive ' + primitive, primitive)

    def configuration_batch_resources_primitive_add(self, primitive, ssh):
        """Create a stopped primitive in batch mode, review it and apply it."""
        print(f"TEST: configuration_batch_resources_primitive_add: Create {primitive}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_resources_primitive_add(primitive, 'Stopped'):
            return False
        return self._apply_batch_resource(ssh, '+primitive ' + primitive, primitive)

    def configuration_batch_edit_resources_primitive_update(self, primitive, ssh):
        """Update primitive utilization through the batch Resources table and apply it."""
        print(f"TEST: configuration_batch_edit_resources_primitive_update: Update {primitive}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_resources_primitive_update(primitive):
            return False
        if not self._apply_batch_resource(ssh, 'foo=bar', primitive):
            return False

        def utilization_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            value = root.find(
                f'./configuration/resources//primitive[@id="{primitive}"]/utilization/nvpair[@name="foo"]')
            return value is not None and value.get('value') == 'bar'

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(utilization_matches)
        except TimeoutException:
            print(f"ERROR: Primitive [{primitive}] utilization foo=bar was not applied to the live CIB")
            return False
        print(f"INFO: Primitive [{primitive}] utilization foo=bar was applied to the live CIB")
        return True

    def configuration_batch_edit_resources_primitive_rename(self, primitive, new_primitive, ssh):
        """Rename the primitive through the batch Resources table and apply it."""
        print(f"TEST: configuration_batch_edit_resources_primitive_rename: Rename {primitive} to {new_primitive}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_resources_primitive_rename(primitive, new_primitive):
            return False
        return self._apply_batch_resource(
            ssh, '+primitive ' + new_primitive, new_primitive, previous=primitive)

    def configuration_batch_resources_group_add(self, group, ssh):
        """Create a group in batch mode, review it and verify it in the live CIB."""
        print(f"TEST: configuration_batch_resources_group_add: Create {group}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_resources_group_add(group):
            return False
        return self._apply_batch_resource(ssh, '+group ' + group, group, resource_type='group')

    def configuration_batch_edit_resources_group_delete(self, group, ssh):
        """Delete a group in batch mode and verify its removal from the live CIB."""
        print(f"TEST: configuration_batch_edit_resources_group_delete: Delete {group}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_resources_group_delete(group):
            return False
        return self._apply_batch_resource(ssh, '-group ' + group, group, present=False, resource_type='group')

    def configuration_batch_resources_clone_add(self, clone, ssh):
        """Create a clone in batch mode, review it and verify it in the live CIB."""
        print(f"TEST: configuration_batch_resources_clone_add: Create {clone}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_resources_clone_add(clone):
            return False
        return self._apply_batch_resource(ssh, '+clone ' + clone, clone, resource_type='clone')

    def configuration_batch_edit_resources_clone_delete(self, clone, ssh):
        """Delete a clone in batch mode and verify its removal from the live CIB."""
        print(f"TEST: configuration_batch_edit_resources_clone_delete: Delete {clone}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_resources_clone_delete(clone):
            return False
        return self._apply_batch_resource(ssh, '-clone ' + clone, clone, present=False, resource_type='clone')

    def configuration_batch_resources_tag_add(self, tag, ssh):
        """Create a tag in batch mode, review it and verify its live reference."""
        print(f"TEST: configuration_batch_resources_tag_add: Create {tag}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_resources_tag_add(tag):
            return False
        return self._apply_batch_tag(ssh, '+tag ' + tag, tag, 'fencing-sbd')

    def configuration_batch_edit_tags_tag_update(self, tag, ssh):
        """Change the tag reference in batch mode, review it and apply it."""
        print(f"TEST: configuration_batch_edit_tags_tag_update: Update {tag}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_tags_tag_update(tag):
            return False
        return self._apply_batch_tag(ssh, '+tag ' + tag, tag, 'dummy_primitive')

    def configuration_batch_edit_tags_tag_rename(self, tag, new_tag, ssh):
        """Rename the tag through the batch Tags table and apply it."""
        print(f"TEST: configuration_batch_edit_tags_tag_rename: Rename {tag} to {new_tag}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_tags_tag_rename(tag, new_tag):
            return False
        return self._apply_batch_tag(
            ssh, '+tag ' + new_tag, new_tag, 'dummy_primitive', previous=tag)

    def configuration_batch_edit_tags_tag_delete(self, tag, ssh):
        """Delete the tag through the batch Tags table and apply it."""
        print(f"TEST: configuration_batch_edit_tags_tag_delete: Delete {tag}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_tags_tag_delete(tag):
            return False
        return self._apply_batch_tag(ssh, '-tag ' + tag, tag, present=False)

    def _apply_batch_tag(self, ssh, expected_change, tag, reference=None, present=True, previous=None):
        """Review and apply a tag change, then verify its live ID and references."""
        if not self._review_and_apply_batch(expected_change):
            return False

        def tag_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            item = root.find(f'./configuration/tags/tag[@id="{tag}"]')
            if previous is not None and root.find(f'./configuration/tags/tag[@id="{previous}"]') is not None:
                return False
            if not present:
                return item is None
            return item is not None and [ref.get('id') for ref in item.findall('obj_ref')] == [reference]

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(tag_matches)
        except TimeoutException:
            print(f"ERROR: Batch change for tag [{tag}] was not applied to the live CIB")
            return False
        print(f"INFO: Batch change for tag [{tag}] was applied to the live CIB")
        return True

    def configuration_batch_resources_alert_add(self, alert, ssh):
        """Create an alert in batch mode, review it and apply it."""
        print(f"TEST: configuration_batch_resources_alert_add: Create {alert}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_resources_alert_add(alert):
            return False
        return self._apply_batch_alert(ssh, '+alert ' + alert, alert)

    def configuration_batch_edit_alerts_alert_update(self, alert, ssh):
        """Add foo=bar through the batch Alerts table and apply it."""
        print(f"TEST: configuration_batch_edit_alerts_alert_update: Update {alert}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_alerts_alert_update(alert):
            return False
        return self._apply_batch_alert(ssh, 'foo=bar', alert, attribute=True)

    def configuration_batch_edit_alerts_alert_rename(self, alert, new_alert, ssh):
        """Rename the alert through the batch Alerts table and apply it."""
        print(f"TEST: configuration_batch_edit_alerts_alert_rename: Rename {alert} to {new_alert}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_alerts_alert_rename(alert, new_alert):
            return False
        return self._apply_batch_alert(
            ssh, '+alert ' + new_alert, new_alert, attribute=True, previous=alert)

    def configuration_batch_edit_alerts_alert_delete(self, alert, ssh):
        """Delete the alert through the batch Alerts table and apply it."""
        print(f"TEST: configuration_batch_edit_alerts_alert_delete: Delete {alert}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_alerts_alert_delete(alert):
            return False
        return self._apply_batch_alert(ssh, '-alert ' + alert, alert, present=False)

    def _apply_batch_alert(self, ssh, expected_change, alert, attribute=False, present=True, previous=None):
        """Review and apply an alert change, then verify its live configuration."""
        if not self._review_and_apply_batch(expected_change):
            return False

        def alert_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            item = root.find(f'./configuration/alerts/alert[@id="{alert}"]')
            if previous is not None and root.find(f'./configuration/alerts/alert[@id="{previous}"]') is not None:
                return False
            if not present:
                return item is None
            if item is None or item.get('path') != '.':
                return False
            return not attribute or item.find('instance_attributes/nvpair[@name="foo"][@value="bar"]') is not None

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(alert_matches)
        except TimeoutException:
            print(f"ERROR: Batch change for alert [{alert}] was not applied to the live CIB")
            return False
        print(f"INFO: Batch change for alert [{alert}] was applied to the live CIB")
        return True

    def configuration_batch_edit_fencing_level_add(self, ssh):
        """Add fencing level 1 in batch mode, review it and apply it."""
        print("TEST: configuration_batch_edit_fencing_level_add")
        node = self._prepare_fencing_fixture(ssh)
        if not node or not self._enter_batch_mode():
            return False
        if not self._add_fencing_level(node):
            return False
        return self._apply_batch_fencing(ssh, '1')

    def configuration_batch_edit_fencing_level_update(self, ssh):
        """Change fencing level 1 to 2 in batch mode and apply it."""
        print("TEST: configuration_batch_edit_fencing_level_update")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_fencing_level_update():
            return False
        return self._apply_batch_fencing(ssh, '2')

    def configuration_batch_edit_fencing_level_delete(self, ssh):
        """Remove the batch topology, apply it and clean up its stopped fixture."""
        print("TEST: configuration_batch_edit_fencing_level_delete")
        if not self._enter_batch_mode():
            return False
        if not self._delete_fencing_level():
            return False
        if not self._apply_batch_fencing(ssh):
            return False
        return self.remove_rsc('topology-sbd')

    def _apply_batch_fencing(self, ssh, index=None):
        """Review the topology diff and verify the applied level or its removal."""
        if not self._review_and_apply_batch('topology-sbd'):
            return False

        def fencing_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            topology = root.find('./configuration/fencing-topology')
            if index is None:
                return topology is None
            if topology is None:
                return False
            levels = topology.findall('fencing-level')
            return (len(levels) == 1 and levels[0].get('target') == NODE_NAME
                    and levels[0].get('index') == index and levels[0].get('devices') == 'topology-sbd')

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(fencing_matches)
        except TimeoutException:
            print("ERROR: The batch fencing topology was not applied to the live CIB")
            return False
        print("INFO: The batch fencing topology was applied to the live CIB")
        return True

    def configuration_batch_constraints_location_add(self, location, ssh):
        """Create a location in batch mode, review it and apply it."""
        print(f"TEST: configuration_batch_constraints_location_add: Create {location}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_constraints_location_add(location):
            return False
        return self._apply_batch_location(ssh, '+location ' + location, location, 'INFINITY')

    def configuration_batch_edit_constraints_location_update(self, location, ssh):
        """Set the batch location score to 100 and apply it."""
        print(f"TEST: configuration_batch_edit_constraints_location_update: Update {location}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_constraints_location_update(location):
            return False
        return self._apply_batch_location(ssh, '+location ' + location, location, '100')

    def configuration_batch_edit_constraints_location_rename(self, location, new_location, ssh):
        """Rename the location through the batch Constraints table and apply it."""
        print(f"TEST: configuration_batch_edit_constraints_location_rename: Rename {location} to {new_location}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_constraints_location_rename(location, new_location):
            return False
        return self._apply_batch_location(
            ssh, '+location ' + new_location, new_location, '100', previous=location)

    def configuration_batch_edit_constraints_location_delete(self, location, ssh):
        """Delete the location through the batch Constraints table and apply it."""
        print(f"TEST: configuration_batch_edit_constraints_location_delete: Delete {location}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_constraints_location_delete(location):
            return False
        return self._apply_batch_location(ssh, '-location ' + location, location, present=False)

    def _apply_batch_location(self, ssh, expected_change, location, score=None, present=True, previous=None):
        """Review and apply a location change, then verify its live configuration."""
        if not self._review_and_apply_batch(expected_change):
            return False

        def location_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            item = root.find(f'./configuration/constraints/rsc_location[@id="{location}"]')
            if previous is not None and root.find(f'./configuration/constraints/rsc_location[@id="{previous}"]') is not None:
                return False
            if not present:
                return item is None
            return (item is not None and item.get('rsc') == 'fencing-sbd'
                    and item.get('node') == NODE_NAME and item.get('score') == score)

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(location_matches)
        except TimeoutException:
            print(f"ERROR: Batch change for location [{location}] was not applied to the live CIB")
            return False
        print(f"INFO: Batch change for location [{location}] was applied to the live CIB")
        return True

    def configuration_batch_constraints_colocation_add(self, colocation, primitive, ssh):
        """Create the colocation in batch mode, review it and apply it."""
        print(f"TEST: configuration_batch_constraints_colocation_add: Create {colocation}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_constraints_colocation_add(colocation, primitive):
            return False
        return self._apply_batch_colocation(ssh, '+colocation ' + colocation, colocation, primitive)

    def configuration_batch_edit_constraints_colocation_delete(self, colocation, ssh):
        """Delete the colocation through the batch Constraints table and apply it."""
        print(f"TEST: configuration_batch_edit_constraints_colocation_delete: Delete {colocation}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_constraints_colocation_delete(colocation):
            return False
        return self._apply_batch_colocation(ssh, '-colocation ' + colocation, colocation, present=False)

    def _apply_batch_colocation(self, ssh, expected_change, colocation, primitive=None, present=True):
        """Review and apply a colocation change and verify its live resources and roles."""
        if not self._review_and_apply_batch(expected_change):
            return False

        def colocation_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            item = root.find(f'./configuration/constraints/rsc_colocation[@id="{colocation}"]')
            if not present:
                return item is None
            if item is None or item.get('score') != 'INFINITY':
                return False
            if item.get('rsc') is not None:
                resources = [(item.get('rsc'), item.get('rsc-role', 'Started')),
                             (item.get('with-rsc'), item.get('with-rsc-role', 'Started'))]
            else:
                resources = [(ref.get('id'), resource_set.get('role', 'Started'))
                             for resource_set in item.findall('resource_set')
                             for ref in resource_set.findall('resource_ref')]
            return resources == [(primitive, 'Started'), ('fencing-sbd', 'Started')]

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(colocation_matches)
        except TimeoutException:
            print(f"ERROR: Batch change for colocation [{colocation}] was not applied to the live CIB")
            return False
        print(f"INFO: Batch change for colocation [{colocation}] was applied to the live CIB")
        return True

    def configuration_batch_edit_node_utilization_add(self, ssh):
        """Add node utilization through batch Edit Configuration and apply it."""
        print("TEST: configuration_batch_edit_node_utilization_add")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_node_utilization_add():
            return False
        return self._apply_batch_node_utilization(ssh, True)

    def configuration_batch_edit_node_utilization_delete(self, ssh):
        """Remove node utilization through batch Edit Configuration and apply it."""
        print("TEST: configuration_batch_edit_node_utilization_delete")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_node_utilization_delete():
            return False
        return self._apply_batch_node_utilization(ssh, False)

    def configuration_batch_constraints_order_add(self, order, primitive, ssh):
        """Create the order in batch mode, review it and apply it."""
        print(f"TEST: configuration_batch_constraints_order_add: Create {order}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_constraints_order_add(order, primitive):
            return False
        return self._apply_batch_order(ssh, '+order ' + order, order, primitive)

    def configuration_batch_edit_constraints_order_delete(self, order, ssh):
        """Delete the order through the batch Constraints table and apply it."""
        print(f"TEST: configuration_batch_edit_constraints_order_delete: Delete {order}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_constraints_order_delete(order):
            return False
        return self._apply_batch_order(ssh, '-order ' + order, order, present=False)

    def _apply_batch_order(self, ssh, expected_change, order, primitive=None, present=True):
        """Review and apply an order change and verify its live resources and actions."""
        if not self._review_and_apply_batch(expected_change):
            return False

        def order_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            item = root.find(f'./configuration/constraints/rsc_order[@id="{order}"]')
            if not present:
                return item is None
            if item is None or item.get('kind', 'Mandatory') != 'Mandatory' or item.get('symmetrical', 'true') != 'true':
                return False
            if item.get('first') is not None:
                resources = [(item.get('first'), item.get('first-action', 'start')),
                             (item.get('then'), item.get('then-action', 'start'))]
            else:
                resources = [(ref.get('id'), resource_set.get('action', 'start'))
                             for resource_set in item.findall('resource_set')
                             for ref in resource_set.findall('resource_ref')]
            return resources == [(primitive, 'start'), ('fencing-sbd', 'start')]

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(order_matches)
        except TimeoutException:
            print(f"ERROR: Batch change for order [{order}] was not applied to the live CIB")
            return False
        print(f"INFO: Batch change for order [{order}] was applied to the live CIB")
        return True

    def configuration_batch_edit_resources_primitive_delete(self, primitive, ssh):
        """Delete the stopped primitive through the batch Resources table and apply it."""
        print(f"TEST: configuration_batch_edit_resources_primitive_delete: Delete {primitive}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_edit_resources_primitive_delete(primitive):
            return False
        return self._apply_batch_resource(ssh, '-primitive ' + primitive, primitive, present=False)

    def configuration_batch_wizards_basic_email(self, ssh):
        """Run the E-Mail wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_basic_email")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_basic_email():
            return False
        return self._apply_batch_email(ssh, True)

    def configuration_batch_wizards_basic_email_cleanup(self, ssh):
        """Remove the E-Mail clone and primitive in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_basic_email_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_basic_email_cleanup():
            return False
        return self._apply_batch_email(ssh, False)

    def _apply_batch_email(self, ssh, present):
        """Review the E-Mail resources and verify the applied clone and primitive."""
        if not self._review_and_apply_batch(('+primitive ' if present else '-primitive ') + 'email1'):
            return False

        def email_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            clone = resources.find('./clone[@id="c-email1"]')
            primitive = resources.find('.//primitive[@id="email1"]')
            if not present:
                return clone is None and primitive is None
            if clone is None or primitive is None or clone.find('./primitive[@id="email1"]') is None:
                return False
            params = {pair.get('name'): pair.get('value')
                      for pair in primitive.findall('./instance_attributes/nvpair')}
            return (primitive.get('type') == 'MailTo' and params.get('email') == 'mail1@suse.de'
                    and params.get('subject') == 'Subject1')

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(email_matches)
        except TimeoutException:
            print("ERROR: The batch E-Mail resource change was not applied to the live CIB")
            return False
        print("INFO: The batch E-Mail resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_basic_virtual_ip(self, virtual_ip, ssh):
        """Stage the Virtual IP wizard, apply it and connect through the new address."""
        print("TEST: configuration_batch_wizards_basic_virtual_ip")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_basic_virtual_ip(virtual_ip, check_connection=False):
            return False
        if not self._apply_batch_resource(ssh, '+primitive vip', 'vip'):
            return False
        return self._check_virtual_ip_connection(virtual_ip.split('/')[0])

    def configuration_batch_wizards_basic_virtual_ip_cleanup(self, ssh):
        """Stop and remove the virtual IP in batch mode, then apply its removal."""
        print("TEST: configuration_batch_wizards_basic_virtual_ip_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self._stop_resource('vip'):
            return False
        if not self.configuration_wizards_basic_virtual_ip_cleanup():
            return False
        return self._apply_batch_resource(ssh, '-primitive vip', 'vip', present=False)

    def configuration_batch_wizards_db_mysql(self, ssh):
        """Run the MySQL wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_db_mysql")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_db_mysql():
            return False
        return self._apply_batch_resource(ssh, '+primitive mysql1', 'mysql1')

    def configuration_batch_wizards_db_mysql_cleanup(self, ssh):
        """Stop and remove the MySQL resource in batch mode and apply its removal."""
        print("TEST: configuration_batch_wizards_db_mysql_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self._stop_resource('mysql1'):
            return False
        if not self.configuration_wizards_db_mysql_cleanup():
            return False
        return self._apply_batch_resource(ssh, '-primitive mysql1', 'mysql1', present=False)

    def configuration_batch_wizards_db_db2(self, ssh):
        """Run the DB2 wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_db_db2")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_db_db2():
            return False
        return self._apply_batch_db2(ssh, True)

    def configuration_batch_wizards_db_db2_cleanup(self, ssh):
        """Stop and remove the DB2 group and primitives in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_db_db2_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_db_db2_cleanup():
            return False
        return self._apply_batch_db2(ssh, False)

    def _apply_batch_db2(self, ssh, present):
        """Review the DB2 resources and verify the applied group and its members."""
        if not self._review_and_apply_batch(('+group ' if present else '-group ') + 'g-db2-database'):
            return False

        def db2_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            group = resources.find('./group[@id="g-db2-database"]')
            members = ['db2-virtual-ip', 'db2-fs', 'db2-database']
            if not present:
                return group is None and not any(
                    resources.find(f'.//primitive[@id="{member}"]') is not None for member in members)
            return group is not None and [item.get('id') for item in group.findall('primitive')] == members

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(db2_matches)
        except TimeoutException:
            print("ERROR: The batch DB2 resource change was not applied to the live CIB")
            return False
        print("INFO: The batch DB2 resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_db_oracle(self, ssh):
        """Run the Oracle wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_db_oracle")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_db_oracle():
            return False
        return self._apply_batch_oracle(ssh, True)

    def configuration_batch_wizards_db_oracle_cleanup(self, ssh):
        """Stop and remove the Oracle resources in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_db_oracle_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_db_oracle_cleanup():
            return False
        return self._apply_batch_oracle(ssh, False)

    def _apply_batch_oracle(self, ssh, present):
        """Review the Oracle diff and verify both resources and constraint cleanup."""
        if not self._review_and_apply_batch(('+primitive ' if present else '-primitive ') + 'oracle'):
            return False

        def oracle_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            database = resources.find('.//primitive[@id="oracle"]')
            listener = resources.find('.//primitive[@id="lsn-oracle"]')
            if present:
                return database is not None and listener is not None
            references = ('rsc', 'with-rsc', 'first', 'then')
            constraints_remain = any(
                item.get(attribute) in ('oracle', 'lsn-oracle')
                for item in root.findall('./configuration/constraints//*') for attribute in references)
            resource_sets_remain = any(
                item.get('id') in ('oracle', 'lsn-oracle')
                for item in root.findall('./configuration/constraints//resource_ref'))
            return database is None and listener is None and not constraints_remain and not resource_sets_remain

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(oracle_matches)
        except TimeoutException:
            print("ERROR: The batch Oracle resource change was not applied to the live CIB")
            return False
        print("INFO: The batch Oracle resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_fencing_libvirt(self, ssh):
        """Run the libvirt fencing wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_fencing_libvirt")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_fencing_libvirt():
            return False
        resource = f'stonith-libvirt-{NODE_NAME}'
        return self._apply_batch_resource(ssh, '+primitive ' + resource, resource)

    def configuration_batch_wizards_fencing_libvirt_cleanup(self, ssh):
        """Stop and remove the libvirt fencing device in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_fencing_libvirt_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_fencing_libvirt_cleanup():
            return False
        resource = f'stonith-libvirt-{NODE_NAME}'
        return self._apply_batch_resource(ssh, '-primitive ' + resource, resource, present=False)

    def configuration_batch_wizards_fencing_sbd(self, ssh):
        """Run the SBD wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_fencing_sbd")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_fencing_sbd():
            return False
        return self._apply_batch_resource(ssh, '+primitive sbd-fencing', 'sbd-fencing')

    def configuration_batch_wizards_fencing_sbd_cleanup(self, ssh):
        """Stop and remove the SBD device in batch mode and apply its removal."""
        print("TEST: configuration_batch_wizards_fencing_sbd_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_fencing_sbd_cleanup():
            return False
        return self._apply_batch_resource(ssh, '-primitive sbd-fencing', 'sbd-fencing', present=False)

    def configuration_batch_wizards_fencing_vcenter_rest(self, ssh):
        """Run the vCenter REST wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_fencing_vcenter_rest")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_fencing_vcenter_rest(ssh):
            return False
        resource = f'vcenter-fencing-{NODE_NAME}'
        return self._apply_batch_resource(ssh, '+primitive ' + resource, resource)

    def configuration_batch_cluster_fencing_disable(self, ssh):
        """Disable fencing through batch Apply before removing the test device."""
        print("TEST: configuration_batch_cluster_fencing_disable")
        if not self._enter_batch_mode():
            return False
        self.click_if_major_version("15", 'configuration')
        self.check_and_click_by_xpath("Click on Cluster Configuration", [Xpath.HREF_CRM_CONFIG_EDIT])
        if not self.test_status:
            return False
        try:
            value = WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'crm_config[crm_config][fencing-enabled]')))
            if value.tag_name == 'select':
                Select(value).select_by_value('false')
            else:
                self.fill_value('crm_config[crm_config][fencing-enabled]', 'false')
            self.check_and_click_by_xpath("Cannot disable fencing", [Xpath.RSC_OK_SUBMIT])
            if not self.test_status or not self.verify_success():
                return False
            self.driver.refresh()
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                lambda driver: driver.find_element(By.NAME, 'crm_config[crm_config][fencing-enabled]')
                .get_attribute('value') == 'false')
        except TimeoutException:
            print("ERROR: Cluster Configuration did not save fencing-enabled=false")
            return False
        if not self._review_and_apply_batch('fencing-enabled=false'):
            return False
        root = ssh.get_cib()
        if root is None:
            return False
        properties = root.findall('./configuration/crm_config/cluster_property_set/nvpair')
        if not any(prop.get('name') == 'fencing-enabled' and prop.get('value') == 'false' for prop in properties):
            print("ERROR: Fencing was not disabled in the live CIB")
            return False
        print("INFO: Applied fencing-enabled=false before vCenter cleanup")
        return True

    def configuration_batch_wizards_fencing_vcenter_rest_cleanup(self, ssh):
        """Remove the vCenter device and restore the fencing setting through batch Apply."""
        print("TEST: configuration_batch_wizards_fencing_vcenter_rest_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_fencing_vcenter_rest_cleanup(ssh):
            return False
        resource = f'vcenter-fencing-{NODE_NAME}'
        if not self._apply_batch_resource(ssh, '-primitive ' + resource, resource, present=False):
            return False
        root = ssh.get_cib()
        if root is None:
            return False
        properties = root.findall('./configuration/crm_config/cluster_property_set/nvpair')
        restored = next((prop.get('value') for prop in properties if prop.get('name') == 'fencing-enabled'), None)
        if restored != self.vcenter_original_fencing_enabled:
            print("ERROR: The original fencing setting was not restored in the live CIB")
            return False
        return True

    def configuration_batch_wizards_filesystem_mount_point(self, ssh):
        """Run the mount-point wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_filesystem_mount_point")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_filesystem_mount_point():
            return False
        return self._apply_batch_resource(ssh, '+primitive filesystem1', 'filesystem1')

    def configuration_batch_wizards_filesystem_mount_point_cleanup(self, ssh):
        """Stop and remove the filesystem in batch mode and apply its removal."""
        print("TEST: configuration_batch_wizards_filesystem_mount_point_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self._stop_resource('filesystem1'):
            return False
        if not self.configuration_wizards_filesystem_mount_point_cleanup():
            return False
        return self._apply_batch_resource(ssh, '-primitive filesystem1', 'filesystem1', present=False)

    def configuration_batch_wizards_filesystem_gfs2(self, ssh):
        """Run the GFS2 wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_filesystem_gfs2")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_filesystem_gfs2():
            return False
        return self._apply_batch_gfs2(ssh, True)

    def configuration_batch_wizards_filesystem_gfs2_cleanup(self, ssh):
        """Stop and remove the GFS2 resources in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_filesystem_gfs2_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_filesystem_gfs2_cleanup():
            return False
        return self._apply_batch_gfs2(ssh, False)

    def _apply_batch_gfs2(self, ssh, present):
        """Review the GFS2 diff and verify the cloned group and both primitives."""
        if not self._review_and_apply_batch(('+clone ' if present else '-clone ') + 'c-dlm'):
            return False

        def gfs2_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            clone = resources.find('./clone[@id="c-dlm"]')
            if not present:
                return (clone is None and resources.find('.//group[@id="g-dlm"]') is None
                        and resources.find('.//primitive[@id="bigfs"]') is None
                        and resources.find('.//primitive[@id="dlm"]') is None)
            if clone is None:
                return False
            group = clone.find('./group[@id="g-dlm"]')
            return group is not None and [item.get('id') for item in group.findall('primitive')] == ['dlm', 'bigfs']

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(gfs2_matches)
        except TimeoutException:
            print("ERROR: The batch GFS2 resource change was not applied to the live CIB")
            return False
        print("INFO: The batch GFS2 resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_filesystem_lvm_drbd(self, ssh):
        """Run the LVM-on-DRBD wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_filesystem_lvm_drbd")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_filesystem_lvm_drbd():
            return False
        return self._apply_batch_lvm_drbd(ssh, True)

    def configuration_batch_wizards_filesystem_lvm_drbd_cleanup(self, ssh):
        """Stop and remove the LVM-on-DRBD resources in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_filesystem_lvm_drbd_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_filesystem_lvm_drbd_cleanup():
            return False
        return self._apply_batch_lvm_drbd(ssh, False)

    def _apply_batch_lvm_drbd(self, ssh, present):
        """Review the LVM-on-DRBD diff and verify both containers and primitives."""
        if not self._review_and_apply_batch(('+group ' if present else '-group ') + 'g-lvm'):
            return False

        def lvm_drbd_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            group = resources.find('./group[@id="g-lvm"]')
            clone = resources.find('./clone[@id="promotable-drbd-data"]')
            if not present:
                return (group is None and clone is None
                        and resources.find('.//primitive[@id="lvm"]') is None
                        and resources.find('.//primitive[@id="drbd-data"]') is None)
            return (group is not None and group.find('./primitive[@id="lvm"]') is not None
                    and clone is not None and clone.find('./primitive[@id="drbd-data"]') is not None)

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(lvm_drbd_matches)
        except TimeoutException:
            print("ERROR: The batch LVM-on-DRBD resource change was not applied to the live CIB")
            return False
        print("INFO: The batch LVM-on-DRBD resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_filesystem_raid_lvm(self, ssh):
        """Run the RAID Hosting LVM wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_filesystem_raid_lvm")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_filesystem_raid_lvm():
            return False
        return self._apply_batch_raid_lvm(ssh, True)

    def configuration_batch_wizards_filesystem_raid_lvm_cleanup(self, ssh):
        """Stop and remove the RAID Hosting LVM resources in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_filesystem_raid_lvm_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_filesystem_raid_lvm_cleanup():
            return False
        return self._apply_batch_raid_lvm(ssh, False)

    def _apply_batch_raid_lvm(self, ssh, present):
        """Review the RAID Hosting LVM diff and verify the group and both primitives."""
        if not self._review_and_apply_batch(('+group ' if present else '-group ') + 'g-raid'):
            return False

        def raid_lvm_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            group = resources.find('./group[@id="g-raid"]')
            if not present:
                return (group is None and resources.find('.//primitive[@id="raid1"]') is None
                        and resources.find('.//primitive[@id="lvm"]') is None)
            return group is not None and [item.get('id') for item in group.findall('primitive')] == ['raid1', 'lvm']

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(raid_lvm_matches)
        except TimeoutException:
            print("ERROR: The batch RAID Hosting LVM resource change was not applied to the live CIB")
            return False
        print("INFO: The batch RAID Hosting LVM resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_nfs_exportfs(self, ssh):
        """Run the NFS export wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_nfs_exportfs")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_nfs_exportfs():
            return False
        return self._apply_batch_resource(ssh, '+primitive exportfs', 'exportfs')

    def configuration_batch_wizards_nfs_exportfs_cleanup(self, ssh):
        """Stop and remove the NFS export in batch mode and apply its removal."""
        print("TEST: configuration_batch_wizards_nfs_exportfs_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self._stop_resource('exportfs'):
            return False
        if not self.configuration_wizards_nfs_exportfs_cleanup():
            return False
        return self._apply_batch_resource(ssh, '-primitive exportfs', 'exportfs', present=False)

    def configuration_batch_wizards_nfs_server(self, ssh):
        """Run the NFS Server wizard against the live-created filesystem fixture."""
        print("TEST: configuration_batch_wizards_nfs_server")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_nfs_server():
            return False
        return self._apply_batch_nfs_server(ssh, True)

    def configuration_batch_wizards_nfs_server_cleanup(self, ssh):
        """Stop and remove the NFS group and export in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_nfs_server_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_nfs_server_cleanup():
            return False
        return self._apply_batch_nfs_server(ssh, False)

    def _apply_batch_nfs_server(self, ssh, present):
        """Verify the NFS group, constraints and preservation of the base filesystem."""
        if not self._review_and_apply_batch(('+group ' if present else '-group ') + 'g-nfs'):
            return False

        def nfs_server_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            if resources.find('.//primitive[@id="filesystem1"]') is None:
                return False
            group = resources.find('./group[@id="g-nfs"]')
            order = root.find('./configuration/constraints/rsc_order[@id="base-then-nfs"]')
            colocation = root.find('./configuration/constraints/rsc_colocation[@id="nfs-with-base"]')
            if not present:
                return (group is None and resources.find('.//primitive[@id="exportfs"]') is None
                        and order is None and colocation is None)
            return (group is not None and group.find('./primitive[@id="exportfs"]') is not None
                    and order is not None and colocation is not None)

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(nfs_server_matches)
        except TimeoutException:
            print("ERROR: The batch NFS Server resource change was not applied to the live CIB")
            return False
        print("INFO: The batch NFS Server resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_sap_ascs(self, ssh):
        """Run the SAP ASCS wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_sap_ascs")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_sap_ascs():
            return False
        return self._apply_batch_sap_ascs(ssh, True)

    def configuration_batch_wizards_sap_ascs_cleanup(self, ssh):
        """Stop and remove the SAP ASCS resources in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_sap_ascs_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_sap_ascs_cleanup():
            return False
        return self._apply_batch_sap_ascs(ssh, False)

    def _apply_batch_sap_ascs(self, ssh, present):
        """Review the SAP ASCS diff and verify the group and three primitives."""
        if not self._review_and_apply_batch(('+group ' if present else '-group ') + 'grp_sap_NA0_sapna0as'):
            return False

        def sap_ascs_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            if resources is None:
                return False
            group = resources.find('./group[@id="grp_sap_NA0_sapna0as"]')
            members = ['rsc_ip_NA0_sapna0as', 'rsc_fs_NA0_sapna0as',
                       'rsc_sapinst_NA0_ASCS00_sapna0as']
            if not present:
                return (group is None and all(
                    resources.find(f'.//primitive[@id="{member}"]') is None for member in members))
            return group is not None and [item.get('id') for item in group.findall('primitive')] == members

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(sap_ascs_matches)
        except TimeoutException:
            print("ERROR: The batch SAP ASCS resource change was not applied to the live CIB")
            return False
        print("INFO: The batch SAP ASCS resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_sap_central_instance(self, ssh):
        """Run the SAP Central Instance wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_sap_central_instance")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_sap_central_instance():
            return False
        return self._apply_batch_sap_central_instance(ssh, True)

    def configuration_batch_wizards_sap_central_instance_cleanup(self, ssh):
        """Stop and remove the SAP Central Instance resources in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_sap_central_instance_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_sap_central_instance_cleanup():
            return False
        return self._apply_batch_sap_central_instance(ssh, False)

    def _apply_batch_sap_central_instance(self, ssh, present):
        """Review the SAP Central Instance diff and verify the group and three primitives."""
        if not self._review_and_apply_batch(('+group ' if present else '-group ') + 'grp_sap_NA0_sapna0ci'):
            return False

        def sap_central_instance_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            if resources is None:
                return False
            group = resources.find('./group[@id="grp_sap_NA0_sapna0ci"]')
            members = ['rsc_ip_NA0_sapna0ci', 'rsc_fs_NA0_sapna0ci',
                       'rsc_sapinst_NA0_DVEBMGS01_sapna0ci']
            if not present:
                return (group is None and all(
                    resources.find(f'.//primitive[@id="{member}"]') is None for member in members))
            return group is not None and [item.get('id') for item in group.findall('primitive')] == members

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(sap_central_instance_matches)
        except TimeoutException:
            print("ERROR: The batch SAP Central Instance resource change was not applied to the live CIB")
            return False
        print("INFO: The batch SAP Central Instance resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_sap_database_instance(self, ssh):
        """Run the SAP Database Instance wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_sap_database_instance")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_sap_database_instance():
            return False
        return self._apply_batch_sap_database_instance(ssh, True)

    def configuration_batch_wizards_sap_database_instance_cleanup(self, ssh):
        """Stop and remove the SAP Database Instance resources in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_sap_database_instance_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self._stop_resource('grp_sapdb_NA0'):
            return False
        if not self.remove_rsc('grp_sapdb_NA0'):
            return False
        if not self._stop_resource('rsc_sabdb_NA0'):
            return False
        if not self.remove_rsc('rsc_sabdb_NA0'):
            return False
        if not self._stop_resource('rsc_fs_NA0_sapna0db'):
            return False
        if not self.remove_rsc('rsc_fs_NA0_sapna0db'):
            return False
        if not self._stop_resource('rsc_ip_NA0_sapna0db'):
            return False
        if not self.remove_rsc('rsc_ip_NA0_sapna0db'):
            return False
        return self._apply_batch_sap_database_instance(ssh, False)

    def _apply_batch_sap_database_instance(self, ssh, present):
        """Review the SAP Database Instance diff and verify the group and three primitives."""
        if not self._review_and_apply_batch(('+group ' if present else '-group ') + 'grp_sapdb_NA0'):
            return False

        def sap_database_instance_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            if resources is None:
                return False
            group = resources.find('./group[@id="grp_sapdb_NA0"]')
            members = ['rsc_ip_NA0_sapna0db', 'rsc_fs_NA0_sapna0db',
                       'rsc_sabdb_NA0']
            if not present:
                return (group is None and all(
                    resources.find(f'.//primitive[@id="{member}"]') is None for member in members))
            return group is not None and [item.get('id') for item in group.findall('primitive')] == members

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(sap_database_instance_matches)
        except TimeoutException:
            print("ERROR: The batch SAP Database Instance resource change was not applied to the live CIB")
            return False
        print("INFO: The batch SAP Database Instance resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_server_apache(self, ssh):
        """Run the Apache Webserver wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_server_apache")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_server_apache():
            return False
        return self._apply_batch_server_apache(ssh, True)

    def configuration_batch_wizards_server_apache_cleanup(self, ssh):
        """Stop and remove the Apache Webserver resources in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_server_apache_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_server_apache_cleanup():
            return False
        return self._apply_batch_server_apache(ssh, False)

    def _apply_batch_server_apache(self, ssh, present):
        """Review the Apache Webserver diff and verify the group and two primitives."""
        if not self._review_and_apply_batch(('+group ' if present else '-group ') + 'g-apache1'):
            return False

        def server_apache_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            if resources is None:
                return False
            group = resources.find('./group[@id="g-apache1"]')
            members = ['apache1-vip', 'apache1']
            if not present:
                return (group is None and all(
                    resources.find(f'.//primitive[@id="{member}"]') is None for member in members))
            return group is not None and [item.get('id') for item in group.findall('primitive')] == members

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(server_apache_matches)
        except TimeoutException:
            print("ERROR: The batch Apache Webserver resource change was not applied to the live CIB")
            return False
        print("INFO: The batch Apache Webserver resource change was applied to the live CIB")
        return True

    def configuration_batch_wizards_server_haproxy(self, ssh):
        """Run the HAProxy wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_server_haproxy")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_server_haproxy():
            return False
        return self._apply_batch_resource(ssh, '+primitive haproxy1', 'haproxy1')

    def configuration_batch_wizards_server_haproxy_cleanup(self, ssh):
        """Stop and remove the HAProxy resource in batch mode and apply its removal."""
        print("TEST: configuration_batch_wizards_server_haproxy_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self._stop_resource('haproxy1'):
            return False
        if not self.configuration_wizards_server_haproxy_cleanup():
            return False
        return self._apply_batch_resource(ssh, '-primitive haproxy1', 'haproxy1', present=False)

    def configuration_batch_wizards_server_nginx(self, ssh):
        """Run the Nginx Webserver wizard in batch mode, review it and apply it."""
        print("TEST: configuration_batch_wizards_server_nginx")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_server_nginx():
            return False
        return self._apply_batch_server_nginx(ssh, True)

    def configuration_batch_wizards_server_nginx_cleanup(self, ssh):
        """Stop and remove the Nginx Webserver resources in batch mode and apply it."""
        print("TEST: configuration_batch_wizards_server_nginx_cleanup")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_wizards_server_nginx_cleanup():
            return False
        return self._apply_batch_server_nginx(ssh, False)

    def _apply_batch_server_nginx(self, ssh, present):
        """Review the Nginx Webserver diff and verify the group and two primitives."""
        if not self._review_and_apply_batch(('+group ' if present else '-group ') + 'g-nginx1'):
            return False

        def server_nginx_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            resources = root.find('./configuration/resources')
            if resources is None:
                return False
            group = resources.find('./group[@id="g-nginx1"]')
            members = ['nginx1-vip', 'nginx1']
            if not present:
                return (group is None and all(
                    resources.find(f'.//primitive[@id="{member}"]') is None for member in members))
            return group is not None and [item.get('id') for item in group.findall('primitive')] == members

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(server_nginx_matches)
        except TimeoutException:
            print("ERROR: The batch Nginx Webserver resource change was not applied to the live CIB")
            return False
        print("INFO: The batch Nginx Webserver resource change was applied to the live CIB")
        return True

    def monitoring_batch_status_primitive_copy(self, ssh):
        """Copy cool_primitive to dum_primitive in batch mode and apply it."""
        print("TEST: monitoring_batch_status_primitive_copy")
        if not self._enter_batch_mode():
            return False
        if not self.monitoring_status_primitive_copy():
            return False
        return self._apply_batch_resource(ssh, '+primitive dum_primitive', 'dum_primitive')

    def monitoring_batch_status_primitive_rename(self, ssh):
        """Stop and rename dum_primitive to dummy_primitive in batch mode and apply it."""
        print("TEST: monitoring_batch_status_primitive_rename")
        if not self._enter_batch_mode():
            return False
        if not self.monitoring_status_primitive_rename():
            return False
        return self._apply_batch_resource(
            ssh, '+primitive dummy_primitive', 'dummy_primitive', previous='dum_primitive')

    def monitoring_batch_status_primitive_delete(self, primitive, ssh):
        """Delete the named primitive from batch Status and apply the deletion."""
        print(f"TEST: monitoring_batch_status_primitive_delete: Delete {primitive}")
        if not self._enter_batch_mode():
            return False
        if not self._stop_resource(primitive):
            return False
        if not self.monitoring_status_primitive_delete(primitive):
            return False
        return self._apply_batch_resource(ssh, '-primitive ' + primitive, primitive, present=False)

    def _stop_resource(self, resource):
        """Stop a live or batch resource through Status and wait until it is stopped."""
        status = self.find_element(By.XPATH, '//a[normalize-space(.)="Status"]')
        if not status:
            return False
        if not status.is_displayed():
            self.check_and_click_by_xpath("Cannot expand Monitoring", ['//a[@href="#monitoringMenu"]'])
        self.check_and_click_by_xpath("Cannot open Status", ['//a[normalize-space(.)="Status"]'])
        if not self.test_status:
            return False
        row_xpath = f'//*[@id="resources"]//tr[td[normalize-space(.)="{resource}"]]'
        row = self.find_element(By.XPATH, row_xpath)
        if not row:
            print(f"ERROR: Couldn't find resource [{resource}] in Status before stopping it")
            return False
        if row.find_elements(By.CSS_SELECTOR, 'a.top i.fa-stop'):
            self.check_and_click_by_xpath(f"Cannot stop [{resource}] before deletion", [
                row_xpath + '//a[contains(@class, "top") and .//i[contains(@class, "fa-stop")]]',
                Xpath.COMMIT_BTN_DANGER
            ])
            if not self.test_status:
                return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.presence_of_element_located((By.XPATH,
                    row_xpath + '//a[contains(@class, "top")]//i[contains(@class, "fa-play")]')))
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.presence_of_element_located((By.XPATH,
                    row_xpath + '//i[translate(@title, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")="stopped"]')))
        except TimeoutException:
            print(f"ERROR: [{resource}] did not stop")
            return False
        return True

    def monitoring_status_fencing_maintenance_enable(self):
        '''
        Set FENCING/sbd in maintenance. Assumes fencing-sbd|stonith-sbd resource is the last one listed on the
        resources table
        Returns:
            boolean: True if successful or False if failed
        '''
        print("TEST: monitoring_status_fencing_maintenance_enable: Placing fencing-sbd|stonith-sbd in maintenance")

        if self.find_element(By.XPATH, Xpath.RSC_ROWS_NEW):
            totalrows = len(self.driver.find_elements(By.XPATH, Xpath.RSC_ROWS_NEW))
            if not totalrows:
                totalrows = 1
            self.check_and_click_by_xpath(Error.FENCING_ERR, [Xpath.DROP_DOWN_FORMAT_NEW.format(totalrows),
                                                            Xpath.FENCING_MAINT_ON_NEW, Xpath.COMMIT_BTN_DANGER])

        if self.verify_success():
            print("INFO: fencing-sbd|stonith-sbd successfully placed in maintenance mode")
            return True
        print("ERROR: failed to place fencing-sbd|stonith-sbd in maintenance mode")
        return False

    def monitoring_status_fencing_maintenance_disable(self):
        '''
        Disable maintenance in FENCING/sbd
        Returns:
            boolean: True if successful or False if failed
        '''
        print("TEST: monitoring_status_fencing_maintenance_disable: Re-activating fencing-sbd|stonith-sbd")
        self.check_and_click_by_xpath(Error.FENCING_ERR_OFF, [Xpath.FENCING_MAINT_OFF, Xpath.COMMIT_BTN_DANGER])
        if self.verify_success():
            print("INFO: fencing-sbd|stonith-sbd successfully reactivated")
            return True
        print("ERROR: failed to reactive fencing-sbd|stonith-sbd from maintenance mode")
        return False

    def _open_status_node_editor(self):
        """Open the current node editor through the Status node operations menu."""
        self.check_and_click_by_xpath("Click on Nodes", [Xpath.HREF_NODES])
        self.check_and_click_by_xpath("Cannot edit the current node from Status", [
            f'//*[@id="nodes"]//tr[td[normalize-space(.)="{NODE_NAME}"]]//button[contains(@class, "dropdown-toggle")]',
            f'//*[@id="nodes"]//tr[td[normalize-space(.)="{NODE_NAME}"]]//a[contains(@href, "/nodes/") and contains(@href, "/edit")]'
        ])
        return self.test_status

    def monitoring_status_node_utilization_add(self):
        """Open the current node from Status and add utilization foo=bar."""
        print("TEST: monitoring_status_node_utilization_add: Add foo=bar to the current node")
        if not self._open_status_node_editor():
            return False
        return self._node_utilization_add()

    def monitoring_status_node_utilization_delete(self):
        """Open the current node from Status and remove utilization foo."""
        print("TEST: monitoring_status_node_utilization_delete: Remove foo from the current node")
        if not self._open_status_node_editor():
            return False
        return self._node_utilization_delete()

    def monitoring_status_node_details(self):
        '''
        Checking details of first cluster node
        Returns:
            boolean: test_status
        '''
        print("TEST: monitoring_status_node_details: Checking details of first cluster node")
        self.click_on('Nodes')
        self.check_and_click_by_xpath("Click on Nodes", [Xpath.HREF_NODES])
        self.check_and_click_by_xpath("Could not find first node pull down menu", [Xpath.NODE_DETAILS])
        if not self.test_status:
            return False
        utilization = self.find_element(By.XPATH,
            '//*[@id="modal-popup" or @id="modal"]//tr['
            '*[self::th or self::td][normalize-space(.)="foo"] and td[contains(., "bar")]]')
        if not utilization:
            print("ERROR: Node details do not contain utilization foo with value bar")
            return False
        self.check_and_click_by_xpath("Could not find button to dismiss node details popup",
                                      [Xpath.DISMISS_MODAL])
        time.sleep(self.timeout_scale)
        return self.test_status

    def monitoring_status_node_recent_events(self, primitive):
        """Check completed local resource operations, allowing probes on non-hosting nodes."""
        print(f"TEST: monitoring_status_node_recent_events: Check recent events for {primitive}")
        self.check_and_click_by_xpath("Click on Nodes", [Xpath.HREF_NODES])
        self.check_and_click_by_xpath("Cannot open node Recent events", [
            f'//*[@id="nodes"]//tr[td[normalize-space(.)="{NODE_NAME}"]]//a[contains(@class, "events") and @title="Recent events"]'
        ])
        if not self.test_status:
            return False
        event = self.find_element(By.XPATH,
            '//*[@id="modal-popup" or @id="modal"]//tr['
            'td[2][normalize-space(.)="dummy_primitive"] and '
            'td[3][normalize-space(.)="dummy_primitive_monitor_0"] and '
            'td[5][starts-with(normalize-space(.), "stopped")] and '
            'td[8]//i[contains(@class, "fa-check")]]')
        if not event:
            print("ERROR: Recent events do not show [dummy_primitive_monitor_0], stopped and complete")
            return False
        event = self.find_element(By.XPATH,
            '//*[@id="modal-popup" or @id="modal"]//tr['
            f'td[2][normalize-space(.)="{primitive}"] and '
            f'((td[3][normalize-space(.)="{primitive}_start_0"] and '
            'td[5][starts-with(normalize-space(.), "started")]) or '
            f'(td[3][normalize-space(.)="{primitive}_monitor_0"] and td[1][normalize-space(.)="7"])) and '
            'td[8]//i[contains(@class, "fa-check")]]')
        if not event:
            print(f"ERROR: Recent events do not show a completed start or not-running probe for [{primitive}]")
            return False
        if event.find_elements(By.XPATH, f'./td[3][normalize-space(.)="{primitive}_start_0"]'):
            event = self.find_element(By.XPATH,
                '//*[@id="modal-popup" or @id="modal"]//tr['
                f'td[2][normalize-space(.)="{primitive}"] and '
                f'td[3][normalize-space(.)="{primitive}_monitor_13000"] and '
                'td[5][starts-with(normalize-space(.), "started")] and '
                'td[8]//i[contains(@class, "fa-check")]]')
            if not event:
                print(f"ERROR: Recent events do not show [{primitive}_monitor_13000], started and complete")
                return False
        event = self.find_element(By.XPATH,
            '//*[@id="modal-popup" or @id="modal"]//tr['
            'td[2][normalize-space(.)="fencing-sbd"] and '
            '((td[3][normalize-space(.)="fencing-sbd_start_0"] and '
            'td[5][starts-with(normalize-space(.), "started")]) or '
            '(td[3][normalize-space(.)="fencing-sbd_monitor_0"] and td[1][normalize-space(.)="7"])) and '
            'td[8]//i[contains(@class, "fa-check")]]')
        if not event:
            print("ERROR: Recent events do not show a completed start or not-running probe for [fencing-sbd]")
            return False
        self.check_and_click_by_xpath("Cannot close Recent events", [Xpath.DISMISS_MODAL])
        if not self.test_status:
            return False
        print("INFO: Recent events show the expected local operations and completion flags")
        return True

    def monitoring_status_node_state_clear(self):
        '''
        Clear state for first node
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: monitoring_status_node_state_clear")
        self.click_on('Nodes')
        self.check_and_click_by_xpath("Click on Nodes", [Xpath.HREF_NODES])
        self.check_and_click_by_xpath("Could not find pull down menu for first cluster node",
                                      [Xpath.OPERATIONS])
        self.click_on('Clear state')
        self.check_and_click_by_xpath("Could not clear the state of the first node",
                                      [Xpath.COMMIT_BTN_DANGER])
        if self.verify_success():
            print("INFO: cleared state of first node successfully")
            time.sleep(2 * self.timeout_scale)
            return True
        print("ERROR: failed to clear state of the first node")
        return False

    def monitoring_status_node_maintenance_enable(self):
        '''
        Switch the first node to maintenance
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: monitoring_status_node_maintenance_enable: switching node to maintenance")
        self.click_on('Nodes')
        self.check_and_click_by_xpath("Click on Nodes", [Xpath.HREF_NODES])
        self.check_and_click_by_xpath(Error.MAINT_TOGGLE_ERR, [Xpath.NODE_MAINT, Xpath.COMMIT_BTN_DANGER])
        if self.verify_success():
            print("INFO: node successfully switched to maintenance mode")
            return True
        print("ERROR: failed to switch node to maintenance mode")
        return False

    def monitoring_status_node_maintenance_disable(self):
        '''
        Switch the first node to ready (disable maintenance)
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: monitoring_status_node_maintenance_disable: switching node to ready")
        self.click_on('Nodes')
        self.check_and_click_by_xpath("Click on Nodes", [Xpath.HREF_NODES])
        self.check_and_click_by_xpath(Error.MAINT_TOGGLE_ERR, [Xpath.NODE_READY, Xpath.COMMIT_BTN_DANGER])
        if self.verify_success():
            print("INFO: node successfully switched to ready mode")
            return True
        print("ERROR: failed to switch node to ready mode")
        return False

    def monitoring_dashboard_cluster_add(self, cluster):
        '''
        Add new cluster
        Args:
            cluster (str): cluster name
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: monitoring_dashboard_cluster_add")
        self.click_on('Dashboard')
        self.check_and_click_by_xpath("Click on Dashboard", [Xpath.HREF_DASHBOARD])
        elem = self.find_element(By.CLASS_NAME, "btn-default")
        if not elem:
            print("ERROR: Couldn't find class 'btn-default'")
            return False
        elem.click()
        elem = self.find_element(By.NAME, "cluster[name]")
        if not elem:
            print("ERROR: Couldn't find element [cluster[name]]. Cannot add cluster")
            return False
        elem.send_keys(cluster)
        elem = self.find_element(By.NAME, "cluster[host]")
        if not elem:
            print("ERROR: Couldn't find element [cluster[host]]. Cannot add cluster")
            return False
        elem.send_keys(self.addr)
        elem = self.find_element(By.NAME, "submit")
        if not elem:
            print("ERROR: Couldn't find submit button")
            return False
        elem.click()
        while True:
            elem = self.find_element(By.PARTIAL_LINK_TEXT, 'Dashboard')
            try:
                elem.click()
                return True
            except WebDriverException:
                time.sleep(1 + self.timeout_scale)
        return False

    def monitoring_dashboard_cluster_delete(self, cluster):
        '''
        Remove cluster
        Args:
            cluster (str): cluster
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: monitoring_dashboard_cluster_delete")
        self.click_on('Dashboard')
        self.check_and_click_by_xpath("Click on Dashboard", [Xpath.HREF_DASHBOARD])
        elem = self.find_element(By.PARTIAL_LINK_TEXT, cluster)
        if not elem:
            print(f"ERROR: Couldn't find cluster [{cluster}]. Cannot remove")
            return False
        elem.click()
        time.sleep(BIG_TIMEOUT)
        elem = self.find_element(By.CLASS_NAME, 'close')
        if not elem:
            print("ERROR: Cannot find cluster remove button")
            return False
        elem.click()
        time.sleep(2 * self.timeout_scale)
        elem = self.find_element(By.CLASS_NAME, 'cancel')
        if not elem:
            print(f"ERROR: No cancel button while removing cluster [{cluster}]")
        else:
            elem.click()
        time.sleep(self.timeout_scale)
        elem = self.find_element(By.CLASS_NAME, 'close')
        elem.click()
        time.sleep(2 * self.timeout_scale)
        elem = self.find_element(By.CLASS_NAME, 'btn-danger')
        if not elem:
            print(f"ERROR: No OK button found while removing cluster [{cluster}]")
        else:
            elem.click()
        if self.verify_success():
            print(f"INFO: Successfully removed cluster: [{cluster}]")
            return True
        print(f"ERROR: Could not remove cluster [{cluster}]")
        return False

    def troubleshooting_history_open(self):
        '''
        Click on history
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: troubleshooting_history_open")
        self.click_if_major_version("15", 'troubleshooting')
        if not self.test_status:
            return False
        return self.click_on('History')

    def troubleshooting_reports_generate(self):
        '''
        Click on Generate report
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: troubleshooting_reports_generate: click on Generate report")
        self.click_if_major_version("15", 'troubleshooting')
        self.click_on('History')
        self.check_and_click_by_xpath("Click on History", [Xpath.HREF_REPORTS])
        if self.find_element(By.XPATH, Xpath.GENERATE_REPORT):
            self.check_and_click_by_xpath("Could not find button for Generate report",
                                          [Xpath.GENERATE_REPORT])
            # Look for actual report
            self.find_element(By.LINK_TEXT, "hawk")
            print("INFO: successfully generated report")
            return True
        print("ERROR: failed to generate report")
        return False

    def troubleshooting_command_log_open(self):
        '''
        Click on command log
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: troubleshooting_command_log_open")
        self.click_if_major_version("15", 'troubleshooting')
        if not self.test_status:
            return False
        return self.click_on('Command Log')

    def troubleshooting_batch_command_log_open(self):
        """Check that a discarded batch command is absent from the live log."""
        print("TEST: troubleshooting_batch_command_log_open")
        attribute = f'batch-log-test-{time.time_ns()}'
        if not self._enter_batch_mode() or not self._open_status_node_editor():
            return False
        if not self._node_utilization_add(attribute, '123'):
            return False
        if not self.troubleshooting_command_log_open():
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                lambda driver: '/cib/hacluster/commands' in driver.current_url
                and driver.find_element(By.ID, 'commands').get_attribute('aria-busy') == 'false'
                and attribute in driver.find_element(By.ID, 'commands').text)
        except TimeoutException:
            print("ERROR: The batch command was not found in Command Log")
            return False
        self.check_and_click_by_xpath("Cannot discard batch changes", [
            '//*[@id="btn-discard-batch"]', Xpath.COMMIT_BTN_DANGER])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.url_contains('/cib/live'))
        except TimeoutException:
            print("ERROR: Discard did not return to live mode")
            return False
        if not self.troubleshooting_command_log_open():
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                lambda driver: '/cib/live/commands' in driver.current_url
                and driver.find_element(By.ID, 'commands').get_attribute('aria-busy') == 'false')
        except TimeoutException:
            print("ERROR: The live Command Log did not load")
            return False
        if attribute in self.driver.find_element(By.ID, 'commands').text:
            print("ERROR: The discarded batch command remains in the live Command Log")
            return False
        print("INFO: The discarded batch command is absent from the live Command Log")
        return True

    def configuration_resources_primitive_add(self, primitive, target_role="Started"):
        '''
        Add primitive resources
        Args:
            primitive (str): primitive
            target_role (str): Started or Stopped
        Returns:
            boolean: True for successful and False for failure
        '''
        print(f"TEST: configuration_resources_primitive_add: Add Resources: Primitive {primitive}")
        self.click_if_major_version("15", 'configuration')
        self.click_on('Resource')
        self.check_and_click_by_xpath("Click on Add Resource", [Xpath.RESOURCES_TYPES])
        self.click_on('rimitive')
        # Fill the primitive
        elem = self.find_element(By.NAME, 'primitive[id]')
        if not elem:
            print(f"ERROR: Couldn't find element [primitive[id]]. Cannot add primitive [{primitive}].")
            return False
        elem.send_keys(primitive)
        elem = self.find_element(By.NAME, 'primitive[clazz]')
        if not elem:
            print(f"ERROR: Couldn't find element [primitive[clazz]]. Cannot add primitive [{primitive}]")
            return False
        elem.click()
        self.check_and_click_by_xpath("Couldn't find value [ocf] for primitive class",
                                      [Xpath.OCF_OPT_LIST])
        provider_option = self.find_element(
            By.CSS_SELECTOR, 'select[name="primitive[provider]"] option[value="pacemaker"]')
        if not provider_option:
            print(f"ERROR: Couldn't find provider [pacemaker]. Cannot add primitive [{primitive}].")
            return False
        Select(provider_option.find_element(By.XPATH, '..')).select_by_value('pacemaker')
        elem = self.find_element(By.NAME, 'primitive[type]')
        if not elem:
            print(f"ERROR: Couldn't find element [primitive[type]]. Cannot add primitive [{primitive}].")
            return False
        elem.click()
        self.check_and_click_by_xpath("Couldn't find value [Dummy] for primitive type",
                                      [Xpath.DUMMY_OPT_LIST])
        # Set start timeout value in 35s
        self.check_and_click_by_xpath("Couldn't find edit button for start operation",
                                      [Xpath.EDIT_START_TIMEOUT, Xpath.MODAL_TIMEOUT])
        self.fill_value('op[timeout]', "35s")
        self.submit_operation_params(". Couldn't Apply changes for start operation")
        # Set stop timeout value in 15s and on-fail
        self.check_and_click_by_xpath("Couldn't find edit button for stop operation",
                                      [Xpath.EDIT_STOP_TIMEOUT, Xpath.MODAL_TIMEOUT])
        self.fill_value('op[timeout]', "15s")
        self.check_and_click_by_xpath("Couldn't add on-fail option for stop operation",
                                      [Xpath.MODAL_STOP])
        self.submit_operation_params(". Couldn't Apply changes for stop operation")
        # Set monitor timeout value in 9s and interval in 13s
        self.check_and_click_by_xpath("Couldn't find edit button for monitor operation",
                                      [Xpath.EDIT_MONITOR_TIMEOUT, Xpath.MODAL_MONITOR_TIMEOUT])
        self.fill_value('op[timeout]', "9s")
        self.fill_value('op[interval]', "13s")
        self.submit_operation_params(". Couldn't Apply changes for monitor operation")
        elem = self.find_element(By.NAME, 'primitive[meta][target-role]')
        if not elem:
            print("ERROR: Couldn't find element [primitive[meta][target-role]]. "
                  f"Cannot add primitive [{primitive}].")
            return False
        time.sleep(1)
        Select(elem).select_by_value(target_role)
        elem = self.find_element(By.NAME, 'submit')
        if not elem:
            print(f"ERROR: Couldn't find submit button for primitive [{primitive}] creation.")
        else:
            elem.click()
        status = self.verify_success()
        if status:
            print(f"INFO: Successfully added primitive [{primitive}] of class [ocf:heartbeat:Dummy]")
        else:
            print(f"ERROR: Could not create primitive [{primitive}]")
        return status

    def monitoring_status_primitive_copy(self):
        '''
        Copy the cool_primitive into dum_primitive. This assumes the cool_primitive
        resource is the first entry in the resources table
        Returns:
            boolean: True if successful or False if failed
        '''
        print("TEST: monitoring_status_primitive_copy: cool_primitive --> cool_primitive + dum_primitive")
        resource_number_from_top = 1 # 1. cool_primitive, 2. fencing-sbd|stonith-sbd
        copy_btn = None

        time.sleep(BIG_TIMEOUT)
        if self.find_element(By.XPATH, Xpath.RSC_ROWS_NEW):
            # First, click on Edit
            time.sleep(2)
            self.check_and_click_by_xpath(Error.COOL_PRIMITIVE_ERR, [Xpath.DROP_DOWN_FORMAT_NEW.format(resource_number_from_top),
                                                                     Xpath.COOL_PRIMITIVE_EDIT])

            # Second, copy the cool_primitive into dum_primitive
            time.sleep(2) # to redirect
            copy_btn = self.find_element(By.NAME, "copy") # search for for '<button name="copy"> (Go hawk)
        else:
            print("ERROR: failed to copy cool_primitive into dum_primitive")
            return False

        if not copy_btn:
            print("ERROR: Couldn't find Copy button")
            return False
        copy_btn.click()

        time.sleep(7) # to fetch meta attributes
        self.fill_value("primitive[id]", "dum_primitive")

        submit_btn = self.find_element(By.NAME, "submit")
        if not submit_btn:
            print("ERROR: Couldn't find Submit button")
            return False
        submit_btn.click()

        if self.verify_success():
            print("INFO: cool_primitive successfully copied into dum_primitive")
            return True

        print("ERROR: failed to copy cool_primitive into dum_primitive")
        return False

    def monitoring_status_primitive_rename(self):
        '''
        Rename the dum_primitive to dummy_primitive. This assumes the dum_primitive
        resource is the second entry in the resources table
        Returns:
            boolean: True if successful or False if failed
        '''
        print("TEST: monitoring_status_primitive_rename: dum_primitive --> dummy_primitive")
        resource_number_from_top = 2 # 1. cool_primitive, 2. dum_primitive, 3. fencing-sbd|stonith-sbd
        input_elem = None

        if self.find_element(By.XPATH, Xpath.RSC_ROWS_NEW):
            # First, stop the cool_primitive
            time.sleep(2)
            self.check_and_click_by_xpath(Error.DUM_PRIMITIVE_ERR,[Xpath.STOP_PRIMITIVE_FORMAT.format(resource_number_from_top),
                                                                    Xpath.COMMIT_BTN_DANGER])

            # Second, click on Edit
            time.sleep(BIG_TIMEOUT)
            self.check_and_click_by_xpath(Error.DUM_PRIMITIVE_ERR, [Xpath.DROP_DOWN_FORMAT.format(resource_number_from_top),
                                                                     Xpath.DUM_PRIMITIVE_EDIT])

            # Third, rename the cool_primitive to dum_primitive
            time.sleep(BIG_TIMEOUT) # wait the redirect finishes
            # search for '<button name="rename"> (Go hawk)
            rename_btn = self.find_element(By.NAME, "rename")
            if not rename_btn:
                print("ERROR: Couldn't find Rename button")
                return False
            rename_btn.click()

            # search for '<input name="renamePopupInputTo"> (Go hawk)
            input_elem = self.find_element(By.NAME, "renamePopupInputTo")
        else:
            print("ERROR: failed to rename dum_primitive into dummy_primitive")
            return False

        if not input_elem:
            print("ERROR: Couldn't find rename input field (id='to' or name='renamePopupInputTo')")
            return False
        input_elem.clear()
        input_elem.send_keys("dummy_primitive")

        # There are 2 submit buttons, one on the main page and another on the popup (the one we need)
        submit_btn = self.find_element(By.XPATH, '//button[@type="submit" and .//i[contains(@class, "fa-save")]]')
        if not submit_btn:
            print("ERROR: Couldn't find Rename-Submit button")
            return False
        submit_btn.click()

        if self.verify_success():
            print("INFO: dum_primitive successfully renamed into dummy_primitive")
            return True
        print("ERROR: failed to rename dum_primitive into dummy_primitive")
        return False

    def monitoring_status_primitive_delete(self, primitive):
        '''
        Delete the named primitive through the Status page and primitive editor.
        Args:
            primitive (str): primitive resource ID
        Returns:
            boolean: True if successful or False if failed
        '''
        print(f"TEST: monitoring_status_primitive_delete: Delete {primitive}")

        time.sleep(BIG_TIMEOUT)
        if self.find_element(By.XPATH, Xpath.RSC_ROWS_NEW):
            # First, click on edit
            time.sleep(2)
            self.check_and_click_by_xpath(f"Cannot edit primitive [{primitive}]", [
                f'//*[@id="resources"]//tr[td[normalize-space(.)="{primitive}"]]//button[contains(@class, "dropdown-toggle")]',
                f'//a[contains(@href, "/primitives/{primitive}/edit")]'])


            # Second, click on Delete
            time.sleep(2) # wait the redirect finishes
            delete_btn = self.find_element(
                By.CSS_SELECTOR, '#copy-rename-delete-container button[name="delete"]')
            if not delete_btn:
                print("ERROR: Couldn't find Delete button")
                return False
            delete_btn.click()

            # Third, confirm deleting
            time.sleep(BIG_TIMEOUT)
            commit_btn = self.find_element(By.CLASS_NAME, "commit")
            if not commit_btn:
                print("ERROR: Couldn't find OK-Commit button")
                return False
            commit_btn.click()

            if self.verify_success():
                print(f"INFO: {primitive} was successfully deleted")
                return True

        print(f"ERROR: failed to delete {primitive}")
        return False

    def remove_rsc(self, name, tab=None, fast=True):
        '''
        Remove resources
        Args:
            name (str): name
            tab (str): optional configuration tab XPath
            fast (bool): halve sleep delays; use False for the original delays
        Returns:
            boolean: True for successful and False for failure
        '''
        print(f"INFO: Remove Resource: {name}")
        delay_scale = 0.5 if fast else 1
        self.check_edit_conf()
        if tab:
            self.check_and_click_by_xpath("Cannot open configuration tab", [tab])
        # resources list does load again after edit configuration page is loaded
        time.sleep(10 * delay_scale)
        self.check_and_click_by_xpath(f"Cannot delete resource [{name}]", [Xpath.HREF_DELETE_FORMAT.format(name)])
        time.sleep(2 * delay_scale)
        self.check_and_click_by_xpath(f"Cannot confirm delete of resource [{name}]", [Xpath.COMMIT_BTN_DANGER])
        time.sleep(20 * delay_scale)
        self.check_and_click_by_xpath("Couldn't find Edit Configuration element", [Xpath.HREF_CONFIG_EDIT])
        if tab:
            self.check_and_click_by_xpath("Cannot reopen configuration tab", [tab])
        time.sleep(3 * delay_scale)
        if not self.test_status:
            print(f"ERROR: One of the elements required to remove resource [{name}] wasn't found")
            return False
        elem = self.find_element(By.XPATH, Xpath.HREF_DELETE_FORMAT.format(name), 5)
        if not elem:
            print(f"INFO: Successfully removed resource [{name}]")
            return True
        print(f"ERROR: Failed to remove resource [{name}]")
        return False

    def configuration_resources_tag_add(self, tag):
        """Create a tag referring to the fencing-sbd resource."""
        print(f"TEST: configuration_resources_tag_add: Adding tag [{tag}]")
        self.click_if_major_version("15", 'configuration')
        self.check_and_click_by_xpath("Click on Add Resource", [Xpath.RESOURCES_TYPES])
        if not self.test_status or not self.click_on('Tag'):
            return False
        elem = self.find_element(By.NAME, 'tag[id]')
        if not elem:
            print("ERROR: Couldn't find text-field [tag[id]] to input tag id")
            return False
        elem.send_keys(tag)
        checkbox = self.find_element(
            By.XPATH, '//input[@type="checkbox" and @value="fencing-sbd"]')
        if not checkbox:
            print("ERROR: Couldn't find fencing-sbd in tag objects")
            return False
        if not checkbox.is_selected():
            checkbox.click()
        try:
            submit = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.XPATH, Xpath.RSC_OK_SUBMIT)))
            submit.click()
        except TimeoutException:
            print("ERROR: Couldn't submit the Create Tag form")
            return False
        if self.verify_success():
            print(f"INFO: Successfully added tag [{tag}] for [fencing-sbd]")
            return True
        print(f"ERROR: Could not create tag [{tag}]")
        return False

    def configuration_edit_tags_tag_update(self, tag):
        """Change the tag reference from fencing-sbd to dummy_primitive."""
        print(f"TEST: configuration_edit_tags_tag_update: Change {tag} to refer to dummy_primitive")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Tags", [Xpath.HREF_TAGS])
        base = '/cib/hacluster' if '/cib/hacluster' in self.driver.current_url else '/cib/live'
        self.check_and_click_by_xpath(f"Cannot edit tag [{tag}]", [
            f'//a[contains(@class, "edit") and @href="{base}/tags/{tag}/edit"]'
        ])
        if not self.test_status:
            return False
        try:
            fencing = WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((
                    By.CSS_SELECTOR, 'input[type="checkbox"][value="fencing-sbd"]')))
            if fencing.is_selected():
                fencing.click()
            primitive = WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((
                    By.CSS_SELECTOR, 'input[type="checkbox"][value="dummy_primitive"]')))
            if not primitive.is_selected():
                primitive.click()
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit'))).click()
        except TimeoutException:
            print("ERROR: Couldn't update the tag objects")
            return False
        if not self.verify_success():
            return False
        self.driver.refresh()
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((
                    By.CSS_SELECTOR, 'input[type="checkbox"][value="dummy_primitive"]')))
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_located_to_be_selected((
                    By.CSS_SELECTOR, 'input[type="checkbox"][value="dummy_primitive"]')))
            fencing = self.find_element(
                By.CSS_SELECTOR, 'input[type="checkbox"][value="fencing-sbd"]')
            if not fencing or fencing.is_selected():
                print("ERROR: The tag still refers to fencing-sbd")
                return False
        except TimeoutException:
            print("ERROR: The tag reference to dummy_primitive was not saved")
            return False
        print("INFO: Successfully changed the tag reference to dummy_primitive")
        return True

    def configuration_edit_tags_tag_rename(self, tag, new_tag):
        """Rename a tag using the Tags table A-button."""
        print(f"TEST: configuration_edit_tags_tag_rename: Rename {tag} to {new_tag}")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Tags", [Xpath.HREF_TAGS])
        self.check_and_click_by_xpath(f"Cannot rename tag [{tag}]", [
            f'//tr[td[normalize-space(.)="{tag}"]]//a[contains(@class, "rename")]'
        ])
        if not self.test_status:
            return False
        self.fill_value('renamePopupInputTo', new_tag)
        self.check_and_click_by_xpath("Cannot confirm the tag rename", [
            '//button[@type="submit" and .//i[contains(@class, "fa-save")]]'
        ])
        if not self.test_status or not self.verify_success():
            print("ERROR: Couldn't rename the tag")
            return False
        self.driver.refresh()
        self.check_and_click_by_xpath("Click on Tags", [Xpath.HREF_TAGS])
        if not self.test_status:
            return False
        row = self.find_element(By.XPATH,
            f'//tr[td[normalize-space(.)="{new_tag}"] and td[normalize-space(.)="dummy_primitive"]]')
        if not row:
            print("ERROR: The renamed tag or its dummy_primitive reference was not saved")
            return False
        print(f"INFO: Successfully renamed the tag to {new_tag}")
        return True

    def configuration_edit_tags_tag_delete(self, tag):
        """Remove a tag from the Edit Configuration Tags tab."""
        print(f"TEST: configuration_edit_tags_tag_delete: Remove Tag: {tag}")
        return self.remove_rsc(tag, Xpath.HREF_TAGS)

    def configuration_resources_alert_add(self, alert):
        """Create an alert with the path set to a dot."""
        print(f"TEST: configuration_resources_alert_add: Adding alert [{alert}]")
        self.click_if_major_version("15", 'configuration')
        self.check_and_click_by_xpath("Click on Add Resource", [Xpath.RESOURCES_TYPES])
        if not self.test_status or not self.click_on('Alert'):
            return False
        for name, value in [('alert[id]', alert), ('alert[path]', '.')]:
            elem = self.find_element(By.NAME, name)
            if not elem:
                print(f"ERROR: Couldn't find text-field [{name}] to create alert")
                return False
            elem.clear()
            elem.send_keys(value)
        try:
            submit = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.XPATH, Xpath.RSC_OK_SUBMIT)))
            submit.click()
        except TimeoutException:
            print("ERROR: Couldn't submit the Create Alert form")
            return False
        if self.verify_success():
            print(f"INFO: Successfully added alert [{alert}] with path [.]")
            return True
        print(f"ERROR: Could not create alert [{alert}]")
        return False

    def configuration_edit_alerts_alert_update(self, alert):
        """Edit an alert from the Alerts table and add instance attribute foo=bar."""
        print(f"TEST: configuration_edit_alerts_alert_update: Add instance attribute foo=bar to {alert}")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Alerts", [Xpath.HREF_ALERTS])
        base = '/cib/hacluster' if '/cib/hacluster' in self.driver.current_url else '/cib/live'
        self.check_and_click_by_xpath(f"Cannot edit alert [{alert}]", [
            f'//a[contains(@class, "edit") and @href="{base}/alerts/{alert}/edit"]'
        ])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
        except TimeoutException:
            print("ERROR: Couldn't load the alert editor")
            return False
        host = self.find_element(By.CSS_SELECTOR, '#alert-params x-inputs-kvgroup')
        if not host:
            print("ERROR: Couldn't find the alert instance attribute control")
            return False
        loaded = self.driver.execute_async_script(
            "const done = arguments[arguments.length - 1];"
            "arguments[0].loaded.then(done);", host)
        if not loaded:
            print("ERROR: Couldn't load the alert instance attribute")
            return False
        name = host.shadow_root.find_element(
            By.CSS_SELECTOR, 'input[aria-label="Instance attribute name"]')
        name.clear()
        name.send_keys('foo')
        host.shadow_root.find_element(By.CSS_SELECTOR, 'button[title="Add Attribute"]').click()
        value = host.shadow_root.find_element(By.CSS_SELECTOR, 'input[aria-label="foo"]')
        value.clear()
        value.send_keys('bar')
        self.check_and_click_by_xpath("Cannot apply the alert instance attribute", [Xpath.RSC_OK_SUBMIT])
        if not self.test_status or not self.verify_success():
            print("ERROR: Couldn't update the alert instance attribute")
            return False
        self.driver.refresh()
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                lambda driver: driver.find_element(By.CSS_SELECTOR, '#alert-params x-inputs-kvgroup')
                .shadow_root.find_element(By.CSS_SELECTOR, 'input[aria-label="foo"]')
                .get_attribute('value') == 'bar')
        except TimeoutException:
            print("ERROR: The alert instance attribute foo=bar was not saved")
            return False
        print("INFO: Successfully saved alert instance attribute foo=bar")
        return True

    def configuration_edit_alerts_alert_rename(self, alert, new_alert):
        """Rename an alert using the Alerts table A-button."""
        print(f"TEST: configuration_edit_alerts_alert_rename: Rename {alert} to {new_alert}")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Alerts", [Xpath.HREF_ALERTS])
        base = '/cib/hacluster' if '/cib/hacluster' in self.driver.current_url else '/cib/live'
        self.check_and_click_by_xpath(f"Cannot rename alert [{alert}]", [
            f'//tr[td[normalize-space(.)="{alert}"]]//a[contains(@class, "rename")]'
        ])
        if not self.test_status:
            return False
        self.fill_value('renamePopupInputTo', new_alert)
        self.check_and_click_by_xpath("Cannot confirm the alert rename", [
            '//button[@type="submit" and .//i[contains(@class, "fa-save")]]'
        ])
        if not self.test_status or not self.verify_success():
            print("ERROR: Couldn't rename the alert")
            return False
        self.driver.refresh()
        self.check_and_click_by_xpath("Click on Alerts", [Xpath.HREF_ALERTS])
        if not self.test_status:
            return False
        row = self.find_element(By.XPATH,
            f'//a[contains(@class, "edit") and @href="{base}/alerts/{new_alert}/edit"]')
        if not row:
            print(f"ERROR: Couldn't find {new_alert} in the Alerts table")
            return False
        print(f"INFO: Successfully renamed the alert to {new_alert}")
        return True

    def configuration_edit_alerts_alert_delete(self, alert):
        """Remove an alert from the Edit Configuration Alerts tab."""
        print(f"TEST: configuration_edit_alerts_alert_delete: Remove Alert: {alert}")
        return self.remove_rsc(alert, Xpath.HREF_ALERTS)

    def configuration_constraints_location_add(self, location):
        """Prefer fencing-sbd on the tested cluster node with an INFINITY score."""
        print(f"TEST: configuration_constraints_location_add: Adding location [{location}]")
        self.click_if_major_version("15", 'configuration')
        self.check_and_click_by_xpath("Click on Add Constraint", [
            '//a[contains(@href, "/constraints/types")]'
        ])
        if not self.test_status or not self.click_on('Location'):
            return False
        elem = self.find_element(By.NAME, 'location[id]')
        if not elem:
            print("ERROR: Couldn't find text-field [location[id]]")
            return False
        elem.send_keys(location)
        resource = self.find_element(
            By.CSS_SELECTOR, 'select[name="location[resources][]"] option[value="fencing-sbd"]')
        if not resource:
            print("ERROR: Couldn't find fencing-sbd in location resources")
            return False
        if not resource.is_selected():
            resource.click()
        score = self.find_element(By.ID, 'simple-score')
        if not score:
            print("ERROR: Couldn't find location score field")
            return False
        score.clear()
        score.send_keys('INFINITY')
        score.send_keys(Keys.TAB)
        try:
            def select_node(driver):
                select = Select(driver.find_element(By.ID, 'simple-node'))
                if not any(option.get_attribute('value') == NODE_NAME for option in select.options):
                    return False
                select.select_by_value(NODE_NAME)
                return True

            WebDriverWait(self.driver, 60).until(select_node)
            submit = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.XPATH, Xpath.RSC_OK_SUBMIT)))
            submit.click()
        except TimeoutException:
            print(f"ERROR: Couldn't select node [{NODE_NAME}] or submit the Create Location form")
            return False
        if self.verify_success():
            print(f"INFO: Successfully added location [{location}] for fencing-sbd on [{NODE_NAME}]")
            return True
        print(f"ERROR: Could not create location [{location}]")
        return False

    def configuration_edit_constraints_location_update(self, location):
        """Change the location score to 100 through the Constraints table editor."""
        print(f"TEST: configuration_edit_constraints_location_update: Set {location} score to 100")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Constraints", [Xpath.HREF_CONSTRAINTS])
        base = '/cib/hacluster' if '/cib/hacluster' in self.driver.current_url else '/cib/live'
        self.check_and_click_by_xpath(f"Cannot edit location [{location}]", [
            f'//a[contains(@class, "edit") and @href="{base}/locations/{location}/edit"]'
        ])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
            score = self.find_element(By.ID, 'simple-score')
            if not score:
                return False
            score.clear()
            score.send_keys('100')
            score.send_keys(Keys.TAB)
            self.check_and_click_by_xpath("Cannot apply the location score", [Xpath.RSC_OK_SUBMIT])
            if not self.test_status or not self.verify_success():
                return False
            self.driver.refresh()
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                lambda driver: driver.find_element(By.ID, 'simple-score')
                .get_attribute('value') == '100')
        except TimeoutException:
            print("ERROR: The location score 100 was not saved")
            return False
        print("INFO: Successfully changed the location score to 100")
        return True

    def configuration_edit_constraints_location_rename(self, location, new_location):
        """Rename the location using the Constraints table A-button."""
        print(f"TEST: configuration_edit_constraints_location_rename: Rename {location} to {new_location}")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Constraints", [Xpath.HREF_CONSTRAINTS])
        base = '/cib/hacluster' if '/cib/hacluster' in self.driver.current_url else '/cib/live'
        self.check_and_click_by_xpath(f"Cannot rename location [{location}]", [
            f'//tr[td[normalize-space(.)="{location}"]]//a[contains(@class, "rename")]'
        ])
        if not self.test_status:
            return False
        self.fill_value('renamePopupInputTo', new_location)
        self.check_and_click_by_xpath("Cannot confirm the location rename", [
            '//button[@type="submit" and .//i[contains(@class, "fa-save")]]'
        ])
        if not self.test_status or not self.verify_success():
            return False
        self.driver.refresh()
        self.check_and_click_by_xpath("Click on Constraints", [Xpath.HREF_CONSTRAINTS])
        if not self.test_status:
            return False
        elem = self.find_element(By.XPATH,
            f'//a[contains(@class, "edit") and @href="{base}/locations/{new_location}/edit"]')
        if not elem:
            print(f"ERROR: Couldn't find {new_location} in the Constraints table")
            return False
        print(f"INFO: Successfully renamed the location to {new_location}")
        return True

    def configuration_edit_constraints_location_delete(self, location):
        """Remove a location from the Edit Configuration Constraints tab."""
        print(f"TEST: configuration_edit_constraints_location_delete: Remove Location: {location}")
        return self.remove_rsc(location, Xpath.HREF_CONSTRAINTS)

    def configuration_constraints_colocation_add(self, colocation, primitive):
        """Colocate the primitive and fencing-sbd in the Started role."""
        print(f"TEST: configuration_constraints_colocation_add: Adding colocation [{colocation}]")
        self.click_if_major_version("15", 'configuration')
        self.check_and_click_by_xpath("Click on Add Constraint", [
            '//a[contains(@href, "/constraints/types")]'
        ])
        if not self.test_status or not self.click_on('Colocation'):
            return False
        for name, value in [('colocation[id]', colocation), ('colocation[score]', 'INFINITY')]:
            elem = self.find_element(By.NAME, name)
            if not elem:
                print(f"ERROR: Couldn't find text-field [{name}]")
                return False
            elem.clear()
            elem.send_keys(value)
        for resource_id in [primitive, 'fencing-sbd']:
            role = self.find_element(By.NAME, 'temp[value]')
            if not role:
                print("ERROR: Couldn't find colocation resource role selector")
                return False
            Select(role).select_by_value('Started')
            resource = self.find_element(
                By.CSS_SELECTOR, f'select[name="temp[selector]"] option[value="{resource_id}"]')
            if not resource:
                print(f"ERROR: Couldn't find [{resource_id}] in colocation resources")
                return False
            resource.click()
        try:
            submit = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.XPATH, Xpath.RSC_OK_SUBMIT)))
            submit.click()
        except TimeoutException:
            print("ERROR: Couldn't submit the Create Colocation form")
            return False
        if self.verify_success():
            print(f"INFO: Successfully added colocation [{colocation}]")
            return True
        print(f"ERROR: Could not create colocation [{colocation}]")
        return False

    def configuration_edit_constraints_colocation_delete(self, colocation):
        """Remove a colocation from the Edit Configuration Constraints tab."""
        print(f"TEST: configuration_edit_constraints_colocation_delete: Remove Colocation: {colocation}")
        return self.remove_rsc(colocation, Xpath.HREF_CONSTRAINTS)

    def configuration_constraints_order_add(self, order, primitive):
        """Order the primitive before fencing-sbd using the Start action."""
        print(f"TEST: configuration_constraints_order_add: Adding order [{order}]")
        self.click_if_major_version("15", 'configuration')
        self.check_and_click_by_xpath("Click on Add Constraint", [
            '//a[contains(@href, "/constraints/types")]'
        ])
        if not self.test_status or not self.click_on('Order'):
            return False
        for name, value in [('order[id]', order), ('order[score]', 'Mandatory')]:
            elem = self.find_element(By.NAME, name)
            if not elem:
                print(f"ERROR: Couldn't find text-field [{name}]")
                return False
            elem.clear()
            elem.send_keys(value)
        symmetrical = self.find_element(By.NAME, 'order[symmetrical]')
        if not symmetrical:
            print("ERROR: Couldn't find order symmetrical selector")
            return False
        Select(symmetrical).select_by_value('true')
        for resource_id in [primitive, 'fencing-sbd']:
            role = self.find_element(By.NAME, 'temp[value]')
            if not role:
                print("ERROR: Couldn't find order resource action selector")
                return False
            Select(role).select_by_value('start')
            resource = self.find_element(
                By.CSS_SELECTOR, f'select[name="temp[selector]"] option[value="{resource_id}"]')
            if not resource:
                print(f"ERROR: Couldn't find [{resource_id}] in order resources")
                return False
            resource.click()
        try:
            submit = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.XPATH, Xpath.RSC_OK_SUBMIT)))
            submit.click()
        except TimeoutException:
            print("ERROR: Couldn't submit the Create Order form")
            return False
        if self.verify_success():
            print(f"INFO: Successfully added order [{order}]")
            return True
        print(f"ERROR: Could not create order [{order}]")
        return False

    def configuration_edit_constraints_order_delete(self, order):
        """Remove a order from the Edit Configuration Constraints tab."""
        print(f"TEST: configuration_edit_constraints_order_delete: Remove Order: {order}")
        return self.remove_rsc(order, Xpath.HREF_CONSTRAINTS)

    def configuration_edit_resources_primitive_update(self, primitive):
        """Edit a primitive from the Resources table and add utilization foo=bar."""
        print(f"TEST: configuration_edit_resources_primitive_update: Add utilization foo=bar to {primitive}")
        self.check_edit_conf()
        base = '/cib/hacluster' if '/cib/hacluster' in self.driver.current_url else '/cib/live'
        self.check_and_click_by_xpath(f"Cannot edit primitive [{primitive}]", [
            f'//a[contains(@class, "edit") and @href="{base}/primitives/{primitive}/edit"]'
        ])
        if not self.test_status:
            return False
        host = self.find_element(By.ID, 'kvgroup-resource_utilizations')
        if not host:
            print("ERROR: Couldn't find the primitive utilization control")
            return False
        loaded = self.driver.execute_async_script(
            "const done = arguments[arguments.length - 1];"
            "arguments[0].loaded.then(done);", host)
        if not loaded:
            print("ERROR: Couldn't load the primitive utilization")
            return False
        name = host.shadow_root.find_element(
            By.CSS_SELECTOR, 'input[aria-label="Instance attribute name"]')
        name.clear()
        name.send_keys('foo')
        host.shadow_root.find_element(By.CSS_SELECTOR, 'button[title="Add Attribute"]').click()
        value = host.shadow_root.find_element(By.CSS_SELECTOR, 'input[aria-label="foo"]')
        value.clear()
        value.send_keys('bar')
        self.check_and_click_by_xpath("Cannot apply the primitive utilization", [Xpath.RSC_OK_SUBMIT])
        if not self.test_status or not self.verify_success():
            print("ERROR: Couldn't update the primitive utilization")
            return False
        self.driver.refresh()
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                lambda driver: driver.find_element(By.ID, 'kvgroup-resource_utilizations')
                .shadow_root.find_element(By.CSS_SELECTOR, 'input[aria-label="foo"]')
                .get_attribute('value') == 'bar')
        except TimeoutException:
            print("ERROR: The primitive utilization foo=bar was not saved")
            return False
        print("INFO: Successfully saved primitive utilization foo=bar")
        return True

    def configuration_edit_resources_primitive_rename(self, primitive, new_primitive):
        """Rename the stopped primitive using the Resources table Rename button."""
        print(f"TEST: configuration_edit_resources_primitive_rename: Rename {primitive} to {new_primitive}")
        self.check_edit_conf()
        base = '/cib/hacluster' if '/cib/hacluster' in self.driver.current_url else '/cib/live'
        self.check_and_click_by_xpath(f"Cannot rename primitive [{primitive}]", [
            f'//tr[td[normalize-space(.)="{primitive}"]]//a[contains(@class, "rename")]'
        ])
        if not self.test_status:
            return False
        self.fill_value('renamePopupInputTo', new_primitive)
        self.check_and_click_by_xpath("Cannot confirm the primitive rename", [
            '//button[@type="submit" and .//i[contains(@class, "fa-save")]]'
        ])
        if not self.test_status or not self.verify_success():
            print("ERROR: Couldn't rename the primitive")
            return False
        self.driver.refresh()
        elem = self.find_element(By.XPATH,
            f'//a[contains(@class, "edit") and @href="{base}/primitives/{new_primitive}/edit"]')
        if not elem:
            print(f"ERROR: Couldn't find {new_primitive} after renaming")
            return False
        print(f"INFO: Successfully renamed the primitive to {new_primitive}")
        return True

    def configuration_edit_resources_primitive_delete(self, primitive):
        '''
        Remove primitive resources
        Args:
            primitive (str): primitive
        Returns:
            boolean: True for successful and False for failure
        '''
        print(f"TEST: configuration_edit_resources_primitive_delete: Remove Primitive: {primitive}")
        return self.remove_rsc(primitive)

    def configuration_edit_resources_clone_delete(self, clone):
        '''
        Remove clone resources
        Args:
            clone (str): clone
        Returns:
            boolean: True for successful and False for failure
        '''
        print(f"TEST: configuration_edit_resources_clone_delete: Remove Clone: {clone}")
        return self.remove_rsc(clone)

    def configuration_edit_resources_group_delete(self, group):
        '''
        Remove group resources
        Args:
            group (str): group
        Returns:
            boolean: True for successful and False for failure
        '''
        print(f"TEST: configuration_edit_resources_group_delete: Remove Group: {group}")
        return self.remove_rsc(group)

    def configuration_resources_clone_add(self, clone):
        '''
        Add clone resources
        Args:
            clone (str): clone
        Returns:
            boolean: True for successful and False for failure
        '''
        print(f"TEST: configuration_resources_clone_add: Adding clone [{clone}]")
        self.click_if_major_version("15", 'configuration')
        self.click_on('Resource')
        self.check_and_click_by_xpath("Click on Add Resource", [Xpath.RESOURCES_TYPES])
        self.check_and_click_by_xpath(f"on Create Clone [{clone}]", [Xpath.CLONE_DATA_HELP_FILTER])
        elem = self.find_element(By.NAME, 'clone[id]')
        if not elem:
            print("ERROR: Couldn't find element [clone[id]]. No text-field where to type clone id")
            return False
        elem.send_keys(clone)

        selections = (
            ('x-select[id="child-resource-xselect"]',
                'select[name="clone[child]"]',
                'option[value*="fencing-sbd"], option[value*="stonith-sbd"]',
                '<x-select id="child-resource-xselect">',
                "'fencing-sbd' option"),
            ('x-kvgroup[id="kvgroup-meta_attributes"]',
                'select[name="clone[meta][target-role]"]',
                'option[value*="topped"]',
                "<x-kvgroup id='kvgroup-meta_attributes'>",
                'Stop option'),
        )

        for host_selector, select_selector, option_selector, host_name, option_name in selections:
            host = self.find_element(By.CSS_SELECTOR, host_selector)
            if not host:
                print(f"ERROR: Couldn't find {host_name}")
                self.test_status = False
                return False

            select = host.shadow_root.find_element(By.CSS_SELECTOR, select_selector)
            if not select:
                print(f"ERROR: Couldn't find {option_name}")
                self.test_status = False
                return False
            select.click()

            option = select.find_element(By.CSS_SELECTOR, option_selector)
            if not option:
                print(f"ERROR: Couldn't find {option_name}")
                self.test_status = False
                return False
            option.click()

        elem = self.find_element(By.XPATH, Xpath.RSC_OK_SUBMIT)
        if not elem:
            print(f"ERROR: Couldn't find element by xpath [{Xpath.RSC_OK_SUBMIT}] while adding clone")
            self.test_status = False
            return
        elem.click()

        time.sleep(7)
        if self.verify_success():
            print(f"INFO: Successfully added clone [{clone}] of [fencing-sbd|stonith-sbd]")
            return True
        print(f"ERROR: Could not create clone [{clone}]")
        return False

    def configuration_resources_group_add(self, group):
        '''
        Add group resources
        Args:
            group (str): group
        Returns:
            boolean: True for successful and False for failure
        '''
        print(f"TEST: configuration_resources_group_add: Adding group [{group}]")
        self.click_if_major_version("15", 'configuration')
        self.click_on('Resource')
        self.check_and_click_by_xpath("Click on Add Resource", [Xpath.RESOURCES_TYPES])
        self.check_and_click_by_xpath(f"while adding group [{group}]", [Xpath.GROUP_DATA_FILTER])
        elem = self.find_element(By.NAME, 'group[id]')
        if not elem:
            print("ERROR: Couldn't find text-field [group[id]] to input group id")
            return False
        elem.send_keys(group)
        self.check_and_click_by_xpath(f"while adding group [{group}]",
                                      [Xpath.FENCING_CHKBOX, Xpath.TARGET_ROLE_FORMAT.format('group'),
                                       Xpath.TARGET_ROLE_STARTED, Xpath.RSC_OK_SUBMIT])
        if self.verify_success():
            print(f"INFO: Successfully added group [{group}] of [fencing-sbd|stonith-sbd]")
            return True
        print(f"ERROR: Could not create group [{group}]")
        return False

    def configuration_edit_show(self, present=False, cib_base="/cib/live"):
        """Open Show from Edit Configuration and check the displayed crm configuration."""
        print("TEST: configuration_edit_show: Open Show configuration")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Cannot open Show configuration", [
            f'//a[@href="{cib_base}/config"]'
        ])
        if not self.test_status:
            return False
        configuration = self.find_element(By.CSS_SELECTOR, 'pre code')
        if not configuration or 'primitive fencing-sbd ' not in configuration.text:
            print("ERROR: Show did not display the fencing-sbd resource configuration")
            return False
        lines = configuration.text.splitlines()
        node_lines = []
        for index, line in enumerate(lines):
            if line.startswith('node ') and NODE_NAME in line.split():
                node_lines.append(line)
                for following in lines[index + 1:]:
                    if following and not following[0].isspace():
                        break
                    node_lines.append(following)
                break
        if not node_lines:
            print("ERROR: Show did not display the current node")
            return False
        node_configuration = ' '.join(node_lines)
        has_utilization = ('utilization' in node_configuration
                           and ('foo=bar' in node_configuration or 'foo="bar"' in node_configuration))
        if has_utilization != present:
            print(f"ERROR: Show node utilization foo=bar presence should be {present}")
            return False
        print("INFO: Successfully displayed the crm configuration")
        return True

    def configuration_edit_xml(self, present=False, cib_base="/cib/live"):
        """Open XML from Edit Configuration and check the displayed configuration XML."""
        print("TEST: configuration_edit_xml: Open XML configuration")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Cannot open XML configuration", [
            f'//a[@href="{cib_base}/config?xml=true"]'
        ])
        if not self.test_status:
            return False
        configuration = self.find_element(By.CSS_SELECTOR, 'pre code')
        if not configuration:
            print("ERROR: XML configuration was not displayed")
            return False
        try:
            root = ET.fromstring(configuration.text)
        except ET.ParseError:
            print("ERROR: The displayed configuration is not valid XML")
            return False
        if root.find('.//primitive[@id="fencing-sbd"]') is None:
            print("ERROR: XML configuration does not contain fencing-sbd")
            return False
        node = root.find(f'.//nodes/node[@uname="{NODE_NAME}"]')
        if node is None:
            print("ERROR: XML configuration does not contain the current node")
            return False
        utilization = node.find('./utilization/nvpair[@name="foo"][@value="bar"]')
        if (utilization is not None) != present:
            print(f"ERROR: XML node utilization foo=bar presence should be {present}")
            return False
        print("INFO: Successfully displayed the XML configuration")
        return True

    def configuration_edit_show_updated(self):
        """Check SHOW after adding the dummy node utilization."""
        print("TEST: configuration_edit_show_updated")
        return self.configuration_edit_show(present=True)

    def configuration_edit_show_restored(self):
        """Check SHOW after removing the dummy node utilization."""
        print("TEST: configuration_edit_show_restored")
        return self.configuration_edit_show(present=False)

    def configuration_edit_xml_updated(self):
        """Check XML after adding the dummy node utilization."""
        print("TEST: configuration_edit_xml_updated")
        return self.configuration_edit_xml(present=True)

    def configuration_edit_xml_restored(self):
        """Check XML after removing the dummy node utilization."""
        print("TEST: configuration_edit_xml_restored")
        return self.configuration_edit_xml(present=False)

    def configuration_batch_edit_show(self):
        """Check the batch SHOW view with foo=bar absent."""
        print("TEST: configuration_batch_edit_show")
        if not self._enter_batch_mode():
            return False
        return self.configuration_edit_show(present=False, cib_base="/cib/hacluster")

    def configuration_batch_edit_show_updated(self):
        """Check the batch SHOW view with foo=bar present."""
        print("TEST: configuration_batch_edit_show_updated")
        if not self._enter_batch_mode():
            return False
        return self.configuration_edit_show(present=True, cib_base="/cib/hacluster")

    def configuration_batch_edit_show_restored(self):
        """Check the batch SHOW view with foo=bar absent."""
        print("TEST: configuration_batch_edit_show_restored")
        if not self._enter_batch_mode():
            return False
        return self.configuration_edit_show(present=False, cib_base="/cib/hacluster")

    def configuration_batch_edit_xml(self):
        """Check the batch XML view with foo=bar absent."""
        print("TEST: configuration_batch_edit_xml")
        if not self._enter_batch_mode():
            return False
        return self.configuration_edit_xml(present=False, cib_base="/cib/hacluster")

    def configuration_batch_edit_xml_updated(self):
        """Check the batch XML view with foo=bar present."""
        print("TEST: configuration_batch_edit_xml_updated")
        if not self._enter_batch_mode():
            return False
        return self.configuration_edit_xml(present=True, cib_base="/cib/hacluster")

    def configuration_batch_edit_xml_restored(self):
        """Check the batch XML view with foo=bar absent."""
        print("TEST: configuration_batch_edit_xml_restored")
        if not self._enter_batch_mode():
            return False
        return self.configuration_edit_xml(present=False, cib_base="/cib/hacluster")

    def configuration_cluster_options_check(self, ssh):
        '''
        The test does two things.
        First, it checks that the available resources are correct.
        Second, that the options of select-type resources are correct.
        The test doesn't create those resources.
        Args:
            ssh (object): HawkTestSSH instance
        Returns:
            boolean: True for successful and False for failure
        '''
        print(f"TEST: configuration_cluster_options_check: Check crm options")
        self.click_if_major_version("15", 'configuration')
        self.check_and_click_by_xpath("Click on Cluster Configuration", [Xpath.HREF_CRM_CONFIG_EDIT])

        ### 1.
        # The rsc_defaults and op_defaults are hardcoded in app/models/tableless.rb
        elem = self.find_element(By.NAME, 'temp_crm_config[rsc_defaults]')
        if not elem:
            print(f"ERROR: Couldn't find element temp_crm_config[rsc_defaults]")
            return False
        lst = elem.text.split('\n')
        if not lst:
            print(f'ERROR: temp_crm_config[rsc_defaults] is empty')
            return False
        for a in ['migration-threshold']:
            if a not in lst:
                lst.append(a)
        for a in lst:
            if a not in LongLiterals.RSC_DEFAULT_ATTRIBUTES.split('\n'):
                print(f'ERROR: temp_crm_config[rsc_defaults] has the WRONG option: {a}')
                return False

        elem = self.find_element(By.NAME, 'temp_crm_config[op_defaults]')
        if not elem:
            print(f"ERROR: Couldn't find element temp_crm_config[op_defaults]")
            return False
        lst = elem.text.split('\n')
        for a in ['timeout', 'record-pending']:
            if a not in lst:
                lst.append(a)
        lst.sort()
        lst2 = LongLiterals.OP_DEFAULT_ATTRIBUTES.split('\n')
        lst2.sort()
        if lst != lst2:
            print(f"ERROR: temp_crm_config[op_defaults] has WRONG values")
            print(f"       Expected: {lst}")
            print(f"       Exist:    {lst2}")
            return False

        # The crm_config is trickier. We should get those attributes from the crm_attribute
        # in the newer versions of pacemaker. If it's an older version of pacemaker
        # let's simply compare it against LongLiterals.CRM_CONFIG_ATTRIBUTES.
        elem = self.find_element(By.NAME, 'temp_crm_config[crm_config]')
        if not elem:
            print(f"ERROR: Couldn't find element temp_crm_config[crm_config]")
            return False

        lst = elem.text.split('\n')
        for a in ['cluster-name', 'stonith-timeout']:
            if a not in lst:
                lst.append(a)
        lst.sort()

        # First try to get the values from the crm_attribute
        if ssh.is_valid_command("crm_attribute --list-options=cluster --all --output-as=xml"):
            out = ssh.get_cluster_conf_ssh_output("crm_attribute --list-options=cluster --all --output-as=xml | grep 'advanced=\"0\"' | sed 's/.*name=\"*\\([^\\\"]*\\)\".*/\\1/'")
            if not all(_ in out for _ in lst):
                print(f'ERROR: {Error.CRM_CONFIG_ADVANCED_ATTRIBUTES}')
                return False
        # If the crm_attribute too old for this
        else:
            for a in lst:
                if a not in LongLiterals.CRM_CONFIG_ATTRIBUTES:
                    print(f'ERROR: {Error.CRM_CONFIG_ADVANCED_ATTRIBUTES}, attr: {a}')
                    return False
        print(f"INFO: Available resources are correct")

        ### 2.
        # Show out all but fence-reaction select-type resources
        # (fence-reaction is a string the pacemaker-controld
        # and a select in the crm_attribute. Let's not overengineer.)
        elem.click()
        for xref in [Xpath.HREF_CRM_CONFIG_NO_QUORUM_POLICY,
                    Xpath.HREF_CRM_CONFIG_FENCING_ACTION,
                    Xpath.HREF_CRM_CONFIG_NODE_HEALTH_STRATEGY,
                    Xpath.HREF_CRM_CONFIG_NODE_PLACEMENT_STRATEGY]:
            self.check_and_click_by_xpath(f'Couldn\'t find {xref} resource in the drop-down list',
                                    [xref])
            time.sleep(1)

        # ["<resource name>", ["<option1>", "<option2>,..."]]
        for check_options in [ ["no-quorum-policy", ["stop", "fence", "freeze", "ignore", "demote", "suicide"]],
                            ["stonith-action", ["reboot", "off", "poweroff"]],
                            ["node-health-strategy", ["none", "migrate-on-red", "only-green", "progressive", "custom"]],
                            ["placement-strategy", ["default", "utilization", "minimal", "balanced"]]]:
            elem = self.find_element(By.NAME, f'crm_config[crm_config][{check_options[0]}]')
            if not elem:
                print(f'ERROR: Couldn\'t find {check_options[0]}')
                return False

            lst = elem.text.split('\n')
            if not lst:
                print(f'ERROR: crm_config[crm_config][{check_options[0]}] is empty')
                return False
            for a in lst:
                if a not in check_options[1]:
                    print(f'ERROR: crm_config[crm_config][{check_options[0]}] has the WRONG option: {a}')
                    return False
        print(f"INFO: Resource options are correct")

        time.sleep(self.timeout_scale)
        return self.test_status


    def configuration_batch_cluster_acl_enable(self, ssh):
        """Enable ACLs in the shadow CIB, apply it and leave them enabled."""
        print("TEST: configuration_batch_cluster_acl_enable")
        root = ssh.get_cib()
        if root is None:
            return False
        original = [prop.get('value') for prop in root.findall(
            './configuration/crm_config/cluster_property_set/nvpair[@name="enable-acl"]')]
        if not self._enter_batch_mode():
            return False
        if not self.configuration_cluster_acl_enable():
            return False
        root = ssh.get_cib()
        if root is None:
            return False
        current = [prop.get('value') for prop in root.findall(
            './configuration/crm_config/cluster_property_set/nvpair[@name="enable-acl"]')]
        if current != original:
            print("ERROR: Enabling ACLs in batch mode changed the live CIB before Apply")
            return False
        if not self._review_and_apply_batch('enable-acl=true' if original != ['true'] else ''):
            return False

        def acl_enabled(driver):
            root = ssh.get_cib()
            return root is not None and root.find(
                './configuration/crm_config/cluster_property_set/nvpair[@name="enable-acl"][@value="true"]') is not None

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(acl_enabled)
        except TimeoutException:
            print("ERROR: Batch enable-acl=true was not applied to the live CIB")
            return False
        print("INFO: Applied enable-acl=true to the live CIB")
        return True

    def configuration_cluster_acl_enable(self):
        """Enable ACLs through Cluster Configuration and leave them enabled."""
        print("TEST: configuration_cluster_acl_enable: Set enable-acl=true")
        self.click_if_major_version("15", 'configuration')
        self.check_and_click_by_xpath("Click on Cluster Configuration", [Xpath.HREF_CRM_CONFIG_EDIT])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
            if not self.driver.find_elements(By.NAME, 'crm_config[crm_config][enable-acl]'):
                picker = self.find_element(By.NAME, 'temp_crm_config[crm_config]')
                if not picker:
                    return False
                Select(picker).select_by_value('enable-acl')
            value = self.find_element(By.NAME, 'crm_config[crm_config][enable-acl]')
            if not value:
                print("ERROR: Couldn't find the enable-acl selector")
                return False
            Select(value).select_by_value('true')
            self.check_and_click_by_xpath("Cannot enable ACLs", [Xpath.RSC_OK_SUBMIT])
            if not self.test_status or not self.verify_success():
                return False
            self.driver.refresh()
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                lambda driver: driver.find_element(By.NAME, 'crm_config[crm_config][enable-acl]')
                .get_attribute('value') == 'true')
        except TimeoutException:
            print("ERROR: Cluster Configuration did not save enable-acl=true")
            return False
        print("INFO: Successfully enabled ACLs")
        return True

    def configuration_batch_roles_role_add(self, ssh, role="dummy-role"):
        """Create a role through the batch editor, review it and apply it."""
        print(f"TEST: configuration_batch_roles_role_add: Create {role}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_roles_role_add(role, cib_base="/cib/hacluster"):
            return False
        return self._apply_batch_role(ssh, 'role ' + role, role, 'read')

    def configuration_batch_roles_role_update(self, ssh):
        """Change dummy-role to write access in batch mode and apply it."""
        print("TEST: configuration_batch_roles_role_update: Update dummy-role")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_roles_role_update(cib_base="/cib/hacluster"):
            return False
        return self._apply_batch_role(ssh, 'write', 'dummy-role', 'write')

    def configuration_batch_roles_role_delete(self, ssh, role="dummy-role"):
        """Delete a role through the batch Roles table and apply its removal."""
        print(f"TEST: configuration_batch_roles_role_delete: Delete {role}")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_roles_role_delete(role, cib_base="/cib/hacluster"):
            return False
        return self._apply_batch_role(ssh, '-role ' + role, role, None)

    def _apply_batch_role(self, ssh, expected_change, role, right):
        """Review the role diff and verify its permission or removal in the live CIB."""
        if not self._review_and_apply_batch(expected_change):
            return False

        def role_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            item = root.find(f'./configuration/acls/acl_role[@id="{role}"]')
            if right is None:
                return item is None
            if item is None:
                return False
            permissions = item.findall('acl_permission')
            return (len(permissions) == 1 and permissions[0].get('kind') == right
                    and permissions[0].get('xpath') == "//primitive[@id='fencing-sbd']")

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(role_matches)
        except TimeoutException:
            print(f"ERROR: Batch role [{role}] permission was not applied to the live CIB")
            return False
        print(f"INFO: Applied batch change for role [{role}]")
        return True

    def configuration_roles_role_add(self, role="dummy-role", cib_base="/cib/live"):
        """Create dummy-role with read access to fencing-sbd."""
        print(f"TEST: configuration_roles_role_add: Create {role}")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Roles'):
            return False
        self.check_and_click_by_xpath("Cannot open Create Role", [f'//a[@href="{cib_base}/roles/new"]'])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
            self.fill_value('role[id]', role)
            right = self.find_element(By.NAME, 'role[rules_attributes][0][right]')
            if not right:
                return False
            Select(right).select_by_value('read')
            self.fill_value('role[rules_attributes][0][tag]', '')
            self.fill_value('role[rules_attributes][0][ref]', '')
            self.fill_value('role[rules_attributes][0][xpath]', "//primitive[@id='fencing-sbd']")
            self.check_and_click_by_xpath("Cannot create the role", [Xpath.RSC_OK_SUBMIT])
            if not self.test_status or not self.verify_success():
                return False
            self.driver.refresh()
            link = self.find_element(By.XPATH, f'//a[@href="{cib_base}/roles/{role}/edit"]')
            if not link:
                print("ERROR: Couldn't find dummy-role after creation")
                return False
        except TimeoutException:
            print("ERROR: Couldn't create dummy-role")
            return False
        print("INFO: Successfully created dummy-role")
        return True

    def configuration_roles_role_update(self, cib_base="/cib/live"):
        """Change dummy-role from read to write access for fencing-sbd."""
        print("TEST: configuration_roles_role_update: Update dummy-role")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Roles'):
            return False
        self.check_and_click_by_xpath("Cannot edit dummy-role", [
            f'//a[@href="{cib_base}/roles/dummy-role/edit"]'
        ])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
            right = self.find_element(By.NAME, 'role[rules_attributes][0][right]')
            if not right:
                return False
            Select(right).select_by_value('write')
            self.fill_value('role[rules_attributes][0][tag]', '')
            self.fill_value('role[rules_attributes][0][ref]', '')
            self.fill_value('role[rules_attributes][0][xpath]', "//primitive[@id='fencing-sbd']")
            self.check_and_click_by_xpath("Cannot update dummy-role", [Xpath.RSC_OK_SUBMIT])
            if not self.test_status or not self.verify_success():
                return False
            self.driver.refresh()
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
            right = self.find_element(By.NAME, 'role[rules_attributes][0][right]')
            xpath = self.find_element(By.NAME, 'role[rules_attributes][0][xpath]')
            if (not right or right.get_attribute('value') != 'write'
                    or not xpath or xpath.get_attribute('value') != "//primitive[@id='fencing-sbd']"):
                print("ERROR: The updated role rule was not saved")
                return False
        except TimeoutException:
            print("ERROR: Couldn't update dummy-role")
            return False
        print("INFO: Successfully updated dummy-role")
        return True

    def configuration_roles_role_delete(self, role="dummy-role", cib_base="/cib/live"):
        """Delete dummy-role through the Roles table."""
        print(f"TEST: configuration_roles_role_delete: Delete {role}")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Roles'):
            return False
        self.check_and_click_by_xpath("Cannot delete dummy-role", [
            f'//a[@href="{cib_base}/roles/{role}" and contains(@class, "delete")]',
            Xpath.COMMIT_BTN_DANGER
        ])
        if not self.test_status or not self.verify_success():
            return False
        self.driver.refresh()
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'table.roles[aria-busy="false"] tbody')))
            if self.driver.find_elements(By.XPATH, f'//a[@href="{cib_base}/roles/{role}/edit"]'):
                print("ERROR: dummy-role was not deleted")
                return False
        except TimeoutException:
            print("ERROR: Couldn't reload the Roles table")
            return False
        print("INFO: Successfully deleted dummy-role")
        return True

    def configuration_batch_targets_target_add(self, ssh):
        """Add dummy-target in batch mode and apply the change."""
        print("TEST: configuration_batch_targets_target_add")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_targets_target_add(cib_base="/cib/hacluster"):
            return False
        return self._apply_batch_target(ssh, 'dummy-target', 'dummy-role')

    def configuration_batch_targets_target_update(self, ssh):
        """Update dummy-target in batch mode and apply the change."""
        print("TEST: configuration_batch_targets_target_update")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_targets_target_update(cib_base="/cib/hacluster"):
            return False
        return self._apply_batch_target(ssh, 'dummy-role2', 'dummy-role2')

    def configuration_batch_targets_target_delete(self, ssh):
        """Delete dummy-target in batch mode and apply the change."""
        print("TEST: configuration_batch_targets_target_delete")
        if not self._enter_batch_mode():
            return False
        if not self.configuration_targets_target_delete(cib_base="/cib/hacluster"):
            return False
        return self._apply_batch_target(ssh, 'dummy-target', None)

    def _apply_batch_target(self, ssh, expected_change, role):
        """Review the target diff and verify its live role assignment or deletion."""
        if not self._review_and_apply_batch(expected_change):
            return False

        def target_matches(driver):
            root = ssh.get_cib()
            if root is None:
                return False
            target = root.find('./configuration/acls/acl_target[@id="dummy-target"]')
            if role is None:
                return target is None
            return target is not None and [item.get('id') for item in target.findall('role')] == [role]

        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(target_matches)
        except TimeoutException:
            print("ERROR: Batch target change was not applied to the live CIB")
            return False
        print("INFO: Applied batch target change to the live CIB")
        return True

    def configuration_targets_target_add(self, cib_base="/cib/live"):
        """Create dummy-target with dummy-role assigned."""
        print("TEST: configuration_targets_target_add: Create dummy-target")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Targets'):
            return False
        self.check_and_click_by_xpath("Cannot open Create ACL Target", [
            f'//a[@href="{cib_base}/users/new"]'
        ])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
            self.fill_value('user[id]', 'dummy-target')
            roles = self.find_element(By.NAME, 'user[roles][]')
            if not roles:
                return False
            Select(roles).select_by_value('dummy-role')
            self.check_and_click_by_xpath("Cannot create dummy-target", [Xpath.RSC_OK_SUBMIT])
            if not self.test_status or not self.verify_success():
                return False
            self.driver.refresh()
            if not self.find_element(By.XPATH, f'//a[@href="{cib_base}/users/dummy-target/edit"]'):
                print("ERROR: Couldn't find dummy-target after creation")
                return False
        except TimeoutException:
            print("ERROR: Couldn't create dummy-target")
            return False
        print("INFO: Successfully created dummy-target")
        return True

    def configuration_targets_target_update(self, cib_base="/cib/live"):
        """Change dummy-target from dummy-role to dummy-role2."""
        print("TEST: configuration_targets_target_update: Update dummy-target")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Targets'):
            return False
        self.check_and_click_by_xpath("Cannot edit dummy-target", [
            f'//a[@href="{cib_base}/users/dummy-target/edit"]'
        ])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
            roles = self.find_element(By.NAME, 'user[roles][]')
            if not roles:
                return False
            Select(roles).deselect_all()
            Select(roles).select_by_value('dummy-role2')
            self.check_and_click_by_xpath("Cannot update dummy-target", [Xpath.RSC_OK_SUBMIT])
            if not self.test_status or not self.verify_success():
                return False
            self.driver.refresh()
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.NAME, 'submit')))
            roles = self.find_element(By.NAME, 'user[roles][]')
            if not roles or [option.get_attribute('value') for option in Select(roles).all_selected_options] != ['dummy-role2']:
                print("ERROR: The target role assignment was not saved")
                return False
        except TimeoutException:
            print("ERROR: Couldn't update dummy-target")
            return False
        print("INFO: Successfully updated dummy-target")
        return True

    def configuration_targets_target_delete(self, cib_base="/cib/live"):
        """Delete dummy-target through the Targets table."""
        print("TEST: configuration_targets_target_delete: Delete dummy-target")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Targets'):
            return False
        self.check_and_click_by_xpath("Cannot delete dummy-target", [
            f'//a[@href="{cib_base}/users/dummy-target" and contains(@class, "delete")]',
            Xpath.COMMIT_BTN_DANGER
        ])
        if not self.test_status or not self.verify_success():
            return False
        self.driver.refresh()
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'table.users[aria-busy="false"] tbody')))
            if self.driver.find_elements(By.XPATH, f'//a[@href="{cib_base}/users/dummy-target/edit"]'):
                print("ERROR: dummy-target was not deleted")
                return False
        except TimeoutException:
            print("ERROR: Couldn't reload the Targets table")
            return False
        print("INFO: Successfully deleted dummy-target")
        return True

    def configuration_edit_node_utilization_add(self):
        """Edit the current node through Edit Configuration and add foo=bar."""
        print("TEST: configuration_edit_node_utilization_add: Add foo=bar to the current node")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Nodes", [Xpath.HREF_NODES])
        self.check_and_click_by_xpath("Cannot edit the current node", [
            f'//tr[td[normalize-space(.)="{NODE_NAME}"]]//a[contains(@href, "/nodes/") and contains(@href, "/edit")]'
        ])
        if not self.test_status:
            return False
        return self._node_utilization_add()

    def _node_utilization_add(self, attribute='foo', attribute_value='bar'):
        host = self.find_element(By.ID, 'kvgroup-node_utilizations')
        if not host:
            print("ERROR: Couldn't find the node utilization control")
            return False
        loaded = self.driver.execute_async_script(
            "const done = arguments[arguments.length - 1];"
            "arguments[0].loaded.then(done);", host)
        if not loaded:
            print("ERROR: Couldn't load the node utilization")
            return False
        name = host.shadow_root.find_element(
            By.CSS_SELECTOR, 'input[aria-label="Instance attribute name"]')
        name.clear()
        name.send_keys(attribute)
        host.shadow_root.find_element(By.CSS_SELECTOR, 'button[title="Add Attribute"]').click()
        value = host.shadow_root.find_element(By.CSS_SELECTOR, f'input[aria-label="{attribute}"]')
        value.clear()
        value.send_keys(attribute_value)
        self.check_and_click_by_xpath("Cannot apply the node utilization", [Xpath.RSC_OK_SUBMIT])
        if not self.test_status or not self.verify_success():
            print("ERROR: Couldn't update the node utilization")
            return False
        self.driver.refresh()
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                lambda driver: driver.find_element(By.ID, 'kvgroup-node_utilizations')
                .shadow_root.find_element(By.CSS_SELECTOR, f'input[aria-label="{attribute}"]')
                .get_attribute('value') == attribute_value)
        except TimeoutException:
            print(f"ERROR: The node utilization {attribute}={attribute_value} was not saved")
            return False
        print(f"INFO: Successfully saved node utilization {attribute}={attribute_value}")
        return True

    def configuration_edit_node_utilization_delete(self):
        """Remove the foo utilization added by configuration_edit_node_utilization_add."""
        print("TEST: configuration_edit_node_utilization_delete: Remove foo from the current node")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Nodes", [Xpath.HREF_NODES])
        self.check_and_click_by_xpath("Cannot edit the current node", [
            f'//tr[td[normalize-space(.)="{NODE_NAME}"]]//a[contains(@href, "/nodes/") and contains(@href, "/edit")]'
        ])
        if not self.test_status:
            return False
        return self._node_utilization_delete()

    def _node_utilization_delete(self):
        host = self.find_element(By.ID, 'kvgroup-node_utilizations')
        if not host:
            print("ERROR: Couldn't find the node utilization control")
            return False
        loaded = self.driver.execute_async_script(
            "const done = arguments[arguments.length - 1];"
            "arguments[0].loaded.then(done);", host)
        if not loaded:
            print("ERROR: Couldn't load the node utilization")
            return False
        value = host.shadow_root.find_element(By.CSS_SELECTOR, 'input[aria-label="foo"]')
        row = value.find_element(By.XPATH, './ancestor::div[contains(@class, "kvsection-row")]')
        row.find_element(By.CSS_SELECTOR, 'button[title="Remove Attribute"]').click()
        self.check_and_click_by_xpath("Cannot apply the node utilization", [Xpath.RSC_OK_SUBMIT])
        if not self.test_status or not self.verify_success():
            print("ERROR: Couldn't remove the node utilization")
            return False
        self.driver.refresh()
        host = self.find_element(By.ID, 'kvgroup-node_utilizations')
        if not host:
            print("ERROR: Couldn't find the node utilization control after reloading")
            return False
        loaded = self.driver.execute_async_script(
            "const done = arguments[arguments.length - 1];"
            "arguments[0].loaded.then(done);", host)
        if not loaded:
            print("ERROR: Couldn't reload the node utilization")
            return False
        if host.shadow_root.find_elements(By.CSS_SELECTOR, 'input[aria-label="foo"]'):
            print("ERROR: The node utilization foo was not removed")
            return False
        print("INFO: Successfully removed node utilization foo")
        return True

    def configuration_edit_fencing_level_add(self, ssh):
        """Create a stopped fencing fixture and add a topology level for the current node."""
        print("TEST: configuration_edit_fencing_level_add: Add fencing level 1")
        node = self._prepare_fencing_fixture(ssh)
        if not node:
            return False
        return self._add_fencing_level(node)

    def _prepare_fencing_fixture(self, ssh):
        """Create the stopped fixture before entering a new batch session."""
        root = ssh.get_cib()
        if root is None:
            return False
        configuration = root.find('configuration')
        properties = {pair.get('name'): pair.get('value')
                      for pair in configuration.findall('./crm_config/cluster_property_set/nvpair')}
        if not any(properties.get(name, '').lower() in ('false', 'off', 'no', '0')
                   for name in ('fencing-enabled', 'stonith-enabled')):
            print("ERROR: This configuration-only test requires fencing to be disabled")
            return False
        if configuration.findall('./fencing-topology/fencing-level'):
            print("ERROR: This test requires an empty fencing topology")
            return False
        if configuration.find('.//primitive[@id="topology-sbd"]') is not None:
            print("ERROR: The topology-sbd test fixture already exists")
            return False
        _, stdout, stderr = ssh.ssh.exec_command(
            'crm --force configure primitive topology-sbd stonith:fence_sbd meta target-role=Stopped')
        if stdout.channel.recv_exit_status() != 0:
            print(f"ERROR: Couldn't create the stopped fencing fixture: {stderr.read().decode()}")
            return False
        return NODE_NAME

    def _add_fencing_level(self, node):
        """Add fencing level 1 through Edit Configuration."""
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Fencing", [Xpath.HREF_FENCING])
        self.check_and_click_by_xpath("Cannot open the fencing topology editor", [
            '//a[contains(@href, "/fencing/edit")]'
        ])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.ID, 'fencing-add'))).click()
            target = self.find_element(By.ID, 'fencing-0-target')
            target.send_keys(node)
            index = self.find_element(By.ID, 'fencing-0-index')
            index.clear()
            index.send_keys('1')
            devices = self.find_element(By.ID, 'fencing-0-devices')
            devices.send_keys('topology-sbd')
            self.check_and_click_by_xpath("Cannot apply the fencing topology", ['//*[@id="fencing-apply"]'])
            if not self.test_status or not self.verify_success():
                return False
            self.driver.refresh()
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.ID, 'fencing-add')))
            if (self.find_element(By.ID, 'fencing-0-target').get_attribute('value') != node
                    or self.find_element(By.ID, 'fencing-0-index').get_attribute('value') != '1'
                    or self.find_element(By.ID, 'fencing-0-devices').get_attribute('value') != 'topology-sbd'):
                print("ERROR: The fencing level was not saved correctly")
                return False
        except TimeoutException:
            print("ERROR: Couldn't add the fencing level")
            return False
        print("INFO: Successfully added fencing level 1")
        return True

    def configuration_edit_fencing_level_update(self):
        """Change the fencing topology level index from 1 to 2."""
        print("TEST: configuration_edit_fencing_level_update: Change fencing level index to 2")
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Fencing", [Xpath.HREF_FENCING])
        self.check_and_click_by_xpath("Cannot open the fencing topology editor", [
            '//a[contains(@href, "/fencing/edit")]'
        ])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.ID, 'fencing-add')))
            index = self.find_element(By.ID, 'fencing-0-index')
            if not index:
                return False
            index.clear()
            index.send_keys('2')
            self.check_and_click_by_xpath("Cannot update the fencing topology", ['//*[@id="fencing-apply"]'])
            if not self.test_status or not self.verify_success():
                return False
            self.driver.refresh()
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.ID, 'fencing-add')))
            index = self.find_element(By.ID, 'fencing-0-index')
            if not index or index.get_attribute('value') != '2':
                print("ERROR: The fencing level index 2 was not saved")
                return False
        except TimeoutException:
            print("ERROR: Couldn't update the fencing level")
            return False
        print("INFO: Successfully changed the fencing level index to 2")
        return True

    def configuration_edit_fencing_level_delete(self, ssh):
        """Remove the topology level and its stopped fencing fixture."""
        print("TEST: configuration_edit_fencing_level_delete: Remove fencing level and fixture")
        if not self._delete_fencing_level():
            return False
        root = ssh.get_cib()
        if root is None:
            return False
        if root.find('./configuration/fencing-topology') is not None:
            print("ERROR: The fencing-topology container was not deleted from the CIB")
            return False
        return self.remove_rsc('topology-sbd')

    def _delete_fencing_level(self):
        """Remove the topology level through the editor without fixture cleanup."""
        self.check_edit_conf()
        self.check_and_click_by_xpath("Click on Fencing", [Xpath.HREF_FENCING])
        self.check_and_click_by_xpath("Cannot open the fencing topology editor", [
            '//a[contains(@href, "/fencing/edit")]'
        ])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.ID, 'fencing-add')))
            self.check_and_click_by_xpath("Cannot delete the fencing level", [
                '//button[@aria-label="Delete level 1"]', Xpath.COMMIT_BTN_DANGER,
                '//*[@id="fencing-apply"]'
            ])
            if not self.test_status or not self.verify_success():
                return False
            self.driver.refresh()
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.element_to_be_clickable((By.ID, 'fencing-add')))
            if self.driver.find_elements(By.CSS_SELECTOR, '#fencing-levels .fencing-level'):
                print("ERROR: The fencing level was not removed")
                return False
        except TimeoutException:
            print("ERROR: Couldn't remove the fencing level")
            return False
        return True

    def configuration_edit_tabs_open(self):
        '''
        Click around edit conf
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: configuration_edit_tabs_open")
        print("TEST: Will click on Constraints, Nodes, Tags, Alerts and Fencing")
        self.check_edit_conf()

        click_list = [
            Xpath.HREF_CONSTRAINTS, Xpath.HREF_NODES, Xpath.HREF_TAGS,
            Xpath.HREF_ALERTS, Xpath.HREF_FENCING
        ]

        self.check_and_click_by_xpath("while checking around edit configuration", click_list)
        return self.test_status

    def configuration_wizards_basic_health(self):
        """Run the Health wizard and check its final success notification."""
        print("TEST: configuration_wizards_basic_health: Run Health wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking Basic', [Xpath.WIZARDS_BASIC])
        if not self.test_status or not self.click_on('Verify health and configuration'):
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on Health Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on Health Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: Health wizard did not complete successfully")
            return False
        print("INFO: Health wizard completed successfully")
        return True

    def configuration_wizards_basic_email(self):
        """Run the E-Mail wizard and check its final success notification."""
        print("TEST: configuration_wizards_basic_email: Run E-Mail wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking Basic', [Xpath.WIZARDS_BASIC])
        if not self.test_status or not self.click_on('E-Mail'):
            return False
        self.fill_value('mailto.id', 'email1')
        self.fill_value('mailto.email', 'mail1@suse.de')
        self.fill_value('mailto.subject', 'Subject1')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on E-Mail Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on E-Mail Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: E-Mail wizard did not complete successfully")
            return False
        print("INFO: E-Mail wizard completed successfully")
        return True

    def configuration_wizards_basic_email_cleanup(self):
        """Remove the clone and primitive created by the E-Mail wizard."""
        print("TEST: configuration_wizards_basic_email_cleanup: Remove E-Mail wizard resources")
        if not self._stop_resource('c-email1'):
            return False
        if not self.remove_rsc('c-email1'):
            return False
        if not self._stop_resource('email1'):
            return False
        return self.remove_rsc('email1')

    def configuration_wizards_db_mysql(self):
        """Run the MySQL/MariaDB Database wizard and check its final success notification."""
        print("TEST: configuration_wizards_db_mysql: Run MySQL/MariaDB Database wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking Database', [Xpath.WIZARDS_DATABASE])
        if not self.test_status or not self.click_on('MySQL/MariaDB Database'):
            return False
        install = self.find_element(By.NAME, 'database.install')
        if not install:
            print("ERROR: Couldn't find [install] selector on MySQL Wizard")
            return False
        Select(install).select_by_value('false')
        self.fill_value('database.id', 'mysql1')
        self.fill_value('database.test_table', 'table1')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on MySQL/MariaDB Database Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on MySQL/MariaDB Database Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: MySQL/MariaDB Database wizard did not complete successfully")
            return False
        print("INFO: MySQL/MariaDB Database wizard completed successfully")
        return True

    def configuration_wizards_db_mysql_cleanup(self):
        """Remove the primitive created by the MySQL wizard."""
        print("TEST: configuration_wizards_db_mysql_cleanup: Remove MySQL wizard resource")
        return self.remove_rsc('mysql1')

    def configuration_wizards_db_db2(self):
        """Configure IBM DB2 using the default resource names and settings."""
        print("TEST: configuration_wizards_db_db2: Run IBM DB2 Database wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking Database', [Xpath.WIZARDS_DATABASE])
        if not self.test_status or not self.click_on('IBM DB2 Database'):
            return False
        self.check_and_click_by_xpath('while opening the DB2 Virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('db2.virtual-ip.ip', '127.0.0.1')
        self.check_and_click_by_xpath('while opening the DB2 filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('db2.filesystem.device', '/dev/null')
        self.fill_value('db2.filesystem.options', 'rw')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on IBM DB2 Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on IBM DB2 Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: IBM DB2 wizard did not complete successfully")
            return False
        print("INFO: IBM DB2 wizard completed successfully")
        return True

    def configuration_wizards_db_db2_cleanup(self):
        """Remove the group and three primitives created by the DB2 wizard."""
        print("TEST: configuration_wizards_db_db2_cleanup: Remove IBM DB2 wizard resources")
        if not self._stop_resource('g-db2-database'):
            return False
        if not self.remove_rsc('g-db2-database'):
            return False
        if not self._stop_resource('db2-virtual-ip'):
            return False
        if not self.remove_rsc('db2-virtual-ip'):
            return False
        if not self._stop_resource('db2-fs'):
            return False
        if not self.remove_rsc('db2-fs'):
            return False
        if not self._stop_resource('db2-database'):
            return False
        return self.remove_rsc('db2-database')

    def configuration_wizards_db_oracle(self):
        """Run the Oracle Database wizard and check its final success notification."""
        print("TEST: configuration_wizards_db_oracle: Run Oracle Database wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking Database', [Xpath.WIZARDS_DATABASE])
        if not self.test_status or not self.click_on('Oracle Database'):
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on Oracle Database Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on Oracle Database Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: Oracle Database wizard did not complete successfully")
            return False
        print("INFO: Oracle Database wizard completed successfully")
        return True

    def configuration_wizards_db_oracle_cleanup(self):
        """Remove the Oracle listener, database and their related constraints."""
        print("TEST: configuration_wizards_db_oracle_cleanup: Remove Oracle wizard resources")
        if not self._stop_resource('lsn-oracle'):
            return False
        if not self.remove_rsc('lsn-oracle'):
            return False
        if not self._stop_resource('oracle'):
            return False
        return self.remove_rsc('oracle')

    def configuration_wizards_fencing_libvirt(self):
        """Run the Fencing for libvirt (fence_virsh) wizard and check its final success notification."""
        print("TEST: configuration_wizards_fencing_libvirt: Run Fencing for libvirt (fence_virsh) wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking FENCING', [Xpath.WIZARDS_FENCING])
        if not self.test_status or not self.click_on('Fencing for libvirt (fence_virsh)'):
            return False
        self.fill_value('fence-virsh.id', 'stonith-libvirt')
        self.fill_value('fence-virsh.target', NODE_NAME)
        self.fill_value('fence-virsh.ip', '192.0.2.1')
        self.fill_value('fence-virsh.username', 'root')
        self.fill_value('fence-virsh.plug', 'guest-node1')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on Fencing for libvirt (fence_virsh) Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on Fencing for libvirt (fence_virsh) Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: Fencing for libvirt (fence_virsh) wizard did not complete successfully")
            return False
        print("INFO: Fencing for libvirt (fence_virsh) wizard completed successfully")
        return True

    def configuration_wizards_fencing_libvirt_cleanup(self):
        """Remove the libvirt fencing resource and its related location constraint."""
        print("TEST: configuration_wizards_fencing_libvirt_cleanup: Remove libvirt wizard resource")
        resource = f'stonith-libvirt-{NODE_NAME}'
        if not self._stop_resource(resource):
            return False
        return self.remove_rsc(resource)

    def configuration_wizards_fencing_sbd(self):
        """Run the SBD, Shared storage based fencing wizard and check its final success notification."""
        print("TEST: configuration_wizards_fencing_sbd: Run SBD, Shared storage based fencing wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking FENCING', [Xpath.WIZARDS_FENCING])
        if not self.test_status or not self.click_on('SBD, Shared storage based fencing'):
            return False
        self.check_and_click_by_xpath('while opening the optional SBD device step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on SBD, Shared storage based fencing Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on SBD, Shared storage based fencing Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: SBD, Shared storage based fencing wizard did not complete successfully")
            return False
        print("INFO: SBD, Shared storage based fencing wizard completed successfully")
        return True

    def configuration_wizards_fencing_sbd_cleanup(self):
        """Remove the resource created by the SBD wizard."""
        print("TEST: configuration_wizards_fencing_sbd_cleanup: Remove SBD wizard resource")
        if not self._stop_resource('sbd-fencing'):
            return False
        return self.remove_rsc('sbd-fencing', fast=False)

    def configuration_wizards_fencing_vcenter_rest(self, ssh):
        """Run the Fencing using vCenter REST API wizard and check its final success notification."""
        print("TEST: configuration_wizards_fencing_vcenter_rest: Run Fencing using vCenter REST API wizard")
        root = ssh.get_cib()
        if root is None:
            return False
        properties = root.findall('./configuration/crm_config/cluster_property_set/nvpair')
        self.vcenter_original_fencing_enabled = next(
            (prop.get('value') for prop in properties if prop.get('name') == 'fencing-enabled'), None)
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking FENCING', [Xpath.WIZARDS_FENCING])
        if not self.test_status or not self.click_on('Fencing using vCenter REST API'):
            return False
        self.fill_value('fence-vmware-rest.node_name', NODE_NAME)
        self.fill_value('fence-vmware-rest.machine_name', 'guest-node1')
        self.fill_value('fence-vmware-rest.server', '192.0.2.1')
        self.fill_value('fence-vmware-rest.username', 'administrator@vsphere.local')
        self.fill_value('fence-vmware-rest.password', 'test-password')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on Fencing using vCenter REST API Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on Fencing using vCenter REST API Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: Fencing using vCenter REST API wizard did not complete successfully")
            return False
        print("INFO: Fencing using vCenter REST API wizard completed successfully")
        return True

    def configuration_wizards_fencing_vcenter_rest_cleanup(self, ssh):
        """Remove the vCenter REST API fencing resource and its related location constraint."""
        print("TEST: configuration_wizards_fencing_vcenter_rest_cleanup: Remove vCenter REST API wizard resource")
        resource = f'vcenter-fencing-{NODE_NAME}'
        if not self._stop_resource(resource):
            return False
        removed = self.remove_rsc(resource)
        if not hasattr(self, 'vcenter_original_fencing_enabled'):
            print("ERROR: Original fencing setting was not captured; cannot restore it")
            return False
        original = self.vcenter_original_fencing_enabled
        command = 'crm_attribute --type crm_config --name fencing-enabled'
        command += ' --delete' if original is None else ' --update ' + shlex.quote(original)
        if '/cib/hacluster' in self.driver.current_url:
            command = 'env CIB_shadow_dir=/var/lib/pacemaker/cib CIB_shadow=hacluster ' + command
        _, stdout, stderr = ssh.ssh.exec_command(command)
        if stdout.channel.recv_exit_status() != 0:
            print(f"ERROR: Couldn't restore the original fencing setting: {stderr.read().decode()}")
            return False
        print("INFO: Restored the original fencing setting")
        return removed

    def configuration_wizards_filesystem_drbd(self):
        """Run the DRBD Block Device wizard and check its final success notification."""
        print("TEST: configuration_wizards_filesystem_drbd: Run DRBD Block Device wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking File System', [Xpath.WIZARDS_FILESYSTEM])
        if not self.test_status or not self.click_on('DRBD Block Device'):
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on DRBD Block Device Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on DRBD Block Device Wizard")
            return False
        elem.click()
        try:
            notification = WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success, .notifications .alert-danger')))
            if 'alert-danger' in notification.get_attribute('class').split():
                print(f"ERROR: DRBD wizard failed: {notification.text}")
                return False
        except TimeoutException:
            print("ERROR: DRBD Block Device wizard did not complete successfully")
            return False
        print("INFO: DRBD Block Device wizard completed successfully")
        return True

    def configuration_wizards_filesystem_drbd_cleanup(self):
        """Remove the promotable clone and primitive created by the DRBD wizard."""
        print("TEST: configuration_wizards_filesystem_drbd_cleanup: Remove DRBD wizard resources")
        if not self.remove_rsc('promotable-drbd-data'):
            return False
        self.driver.refresh()
        return self.remove_rsc('drbd-data')

    def configuration_wizards_filesystem_mount_point(self):
        """Run the File System (mount point) wizard and check its final success notification."""
        print("TEST: configuration_wizards_filesystem_mount_point: Run File System (mount point) wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking File System', [Xpath.WIZARDS_FILESYSTEM])
        if not self.test_status or not self.click_on('File System (mount point)'):
            return False
        self.fill_value('filesystem.id', 'filesystem1')
        self.fill_value('filesystem.device', '/dev/null')
        self.fill_value('filesystem.directory', '/mnt/filesystem1')
        self.fill_value('filesystem.fstype', 'xfs')
        self.fill_value('filesystem.options', 'rw')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on File System (mount point) Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on File System (mount point) Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: File System (mount point) wizard did not complete successfully")
            return False
        print("INFO: File System (mount point) wizard completed successfully")
        return True

    def configuration_wizards_filesystem_mount_point_cleanup(self):
        """Remove the resource created by the File System mount-point wizard."""
        print("TEST: configuration_wizards_filesystem_mount_point_cleanup: Remove filesystem wizard resource")
        return self.remove_rsc('filesystem1')

    def configuration_wizards_filesystem_gfs2(self):
        """Run the GFS2 File System (Cloned) wizard and check its final success notification."""
        print("TEST: configuration_wizards_filesystem_gfs2: Run GFS2 File System (Cloned) wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking File System', [Xpath.WIZARDS_FILESYSTEM])
        if not self.test_status or not self.click_on('GFS2 File System (Cloned)'):
            return False
        self.fill_value('gfs2.id', 'bigfs')
        self.fill_value('gfs2.directory', '/mnt/bigfs')
        self.fill_value('gfs2.device', '/dev/null')
        self.fill_value('gfs2.options', 'rw')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on GFS2 File System (Cloned) Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on GFS2 File System (Cloned) Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: GFS2 File System (Cloned) wizard did not complete successfully")
            return False
        print("INFO: GFS2 File System (Cloned) wizard completed successfully")
        return True

    def configuration_wizards_filesystem_gfs2_cleanup(self):
        """Remove the cloned group and resources created by the GFS2 wizard."""
        print("TEST: configuration_wizards_filesystem_gfs2_cleanup: Remove GFS2 wizard resources")
        if not self._stop_resource('c-dlm'):
            return False
        if not self.remove_rsc('c-dlm'):
            return False
        if not self._stop_resource('g-dlm'):
            return False
        if not self.remove_rsc('g-dlm'):
            return False
        if not self._stop_resource('bigfs'):
            return False
        if not self.remove_rsc('bigfs'):
            return False
        if not self._stop_resource('dlm'):
            return False
        return self.remove_rsc('dlm')

    def configuration_wizards_filesystem_lvm_drbd(self):
        """Run the LVM Group on DRBD wizard and check its final success notification."""
        print("TEST: configuration_wizards_filesystem_lvm_drbd: Run LVM Group on DRBD wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking File System', [Xpath.WIZARDS_FILESYSTEM])
        if not self.test_status or not self.click_on('LVM Group on DRBD'):
            return False
        self.check_and_click_by_xpath('while opening the DRBD step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the LVM step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('lvm-drbd.lvm.vgname', 'vg1')
        self.fill_value('lvm-drbd.lvm.vg_access_mode', 'system_id')
        self.check_and_click_by_xpath('while opening the optional filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on LVM Group on LVM Group on DRBD Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on LVM Group on LVM Group on DRBD Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: LVM Group on DRBD wizard did not complete successfully")
            return False
        print("INFO: LVM Group on DRBD wizard completed successfully")
        return True

    def configuration_wizards_filesystem_lvm_drbd_cleanup(self):
        """Remove the group, promotable clone and primitives from the LVM DRBD wizard."""
        print("TEST: configuration_wizards_filesystem_lvm_drbd_cleanup: Remove LVM Group on DRBD wizard resources")
        if not self._stop_resource('g-lvm'):
            return False
        if not self.remove_rsc('g-lvm'):
            return False
        if not self._stop_resource('lvm'):
            return False
        if not self.remove_rsc('lvm'):
            return False
        if not self._stop_resource('promotable-drbd-data'):
            return False
        if not self.remove_rsc('promotable-drbd-data'):
            return False
        if not self._stop_resource('drbd-data'):
            return False
        return self.remove_rsc('drbd-data')

    def configuration_wizards_filesystem_raid_lvm(self):
        """Run the RAID Hosting LVM wizard and check its final success notification."""
        print("TEST: configuration_wizards_filesystem_raid_lvm: Run RAID Hosting LVM wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking File System', [Xpath.WIZARDS_FILESYSTEM])
        if not self.test_status or not self.click_on('RAID Hosting LVM'):
            return False
        self.check_and_click_by_xpath('while opening the RAID step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the LVM step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('raid-lvm.lvm.vgname', 'vg1')
        self.fill_value('raid-lvm.lvm.vg_access_mode', 'system_id')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on RAID Hosting LVM Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on RAID Hosting LVM Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: RAID Hosting LVM wizard did not complete successfully")
            return False
        print("INFO: RAID Hosting LVM wizard completed successfully")
        return True

    def configuration_wizards_filesystem_raid_lvm_cleanup(self):
        """Remove the group and primitives created by the RAID Hosting LVM wizard."""
        print("TEST: configuration_wizards_filesystem_raid_lvm_cleanup: Remove RAID Hosting LVM wizard resources")
        if not self._stop_resource('g-raid'):
            return False
        if not self.remove_rsc('g-raid'):
            return False
        if not self._stop_resource('raid1'):
            return False
        if not self.remove_rsc('raid1'):
            return False
        if not self._stop_resource('lvm'):
            return False
        return self.remove_rsc('lvm')

    def configuration_wizards_nfs_exportfs(self):
        """Run the NFS Exported File System wizard and check its final success notification."""
        print("TEST: configuration_wizards_nfs_exportfs: Run NFS Exported File System wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking NFS', [Xpath.WIZARDS_NFS])
        if not self.test_status or not self.click_on('NFS Exported File System'):
            return False
        self.fill_value('exportfs.clientspec', '127.0.0.1')
        self.fill_value('exportfs.directory', '/mnt')
        self.fill_value('exportfs.options', 'rw,mountpoint')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on NFS Exported NFS Exported File System Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on NFS Exported NFS Exported File System Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: NFS Exported File System wizard did not complete successfully")
            return False
        print("INFO: NFS Exported File System wizard completed successfully")
        return True

    def configuration_wizards_nfs_exportfs_cleanup(self):
        """Remove the resource created by the NFS Exported File System wizard."""
        print("TEST: configuration_wizards_nfs_exportfs_cleanup: Remove NFS export wizard resource")
        return self.remove_rsc('exportfs')

    def configuration_wizards_nfs_server(self):
        """Run the NFS Server wizard and check its final success notification."""
        print("TEST: configuration_wizards_nfs_server: Run NFS Server wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking NFS', [Xpath.WIZARDS_NFS])
        if not self.test_status or not self.click_on('NFS Server'):
            return False
        self.fill_value('nfsserver.base-id', 'filesystem1')
        self.check_and_click_by_xpath('while opening the optional NFSv4 root step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the exported NFS mount point step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('nfsserver.exportfs.clientspec', '127.0.0.1')
        self.check_and_click_by_xpath('while opening the optional virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on NFS Exported NFS Server Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on NFS Exported NFS Server Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: NFS Server wizard did not complete successfully")
            return False
        print("INFO: NFS Server wizard completed successfully")
        return True

    def configuration_wizards_nfs_server_cleanup(self):
        """Remove the NFS group and export, retaining the base filesystem fixture."""
        print("TEST: configuration_wizards_nfs_server_cleanup: Remove NFS Server wizard resources")
        if not self._stop_resource('g-nfs'):
            return False
        if not self.remove_rsc('g-nfs'):
            return False
        if not self._stop_resource('exportfs'):
            return False
        return self.remove_rsc('exportfs')

    def configuration_wizards_nfs_server_lvm_drbd(self):
        """Run the NFS Server on LVM and DRBD wizard and check its final success notification."""
        print("TEST: configuration_wizards_nfs_server_lvm_drbd: Run NFS Server on LVM and DRBD wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking NFS', [Xpath.WIZARDS_NFS])
        if not self.test_status or not self.click_on('NFS Server on LVM and DRBD'):
            return False
        self.check_and_click_by_xpath('while opening the DRBD step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the LVM step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('nfsserver-lvm-drbd.lvm.vg_access_mode', 'system_id')
        self.check_and_click_by_xpath('while opening the optional example filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the optional NFSv4 root step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the optional NFS export step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the optional virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on NFS Server on LVM and DRBD Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on NFS Server on LVM and DRBD Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: NFS Server on LVM and DRBD wizard did not complete successfully")
            return False
        print("INFO: NFS Server on LVM and DRBD wizard completed successfully")
        return True

    def configuration_wizards_nfs_server_lvm_drbd_cleanup(self):
        """Remove the groups, clones and primitives from the combined NFS wizard."""
        print("TEST: configuration_wizards_nfs_server_lvm_drbd_cleanup: Remove NFS Server on LVM and DRBD resources")
        if not self.remove_rsc('g-nfs'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('lvm'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('promotable-drbd-data'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('drbd-data'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('cl-nfsserver'):
            return False
        self.driver.refresh()
        return self.remove_rsc('nfsserver')

    def configuration_wizards_sap_ascs(self):
        """Run the SAP ASCS Instance wizard and check its final success notification."""
        print("TEST: configuration_wizards_sap_ascs: Run SAP ASCS Instance wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking SAP', [Xpath.WIZARDS_SAP])
        if not self.test_status or not self.click_on('SAP ASCS Instance'):
            return False
        self.check_and_click_by_xpath('while opening the SAP instance step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-as.filesystem.device', '/dev/null')
        self.fill_value('sap-as.filesystem.fstype', 'xfs')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on SAP ASCS Instance Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on SAP ASCS Instance Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: SAP ASCS Instance wizard did not complete successfully")
            return False
        print("INFO: SAP ASCS Instance wizard completed successfully")
        return True

    def configuration_wizards_sap_ascs_cleanup(self):
        """Remove the group and three primitives created by the SAP ASCS wizard."""
        print("TEST: configuration_wizards_sap_ascs_cleanup: Remove SAP ASCS wizard resources")
        if not self._stop_resource('grp_sap_NA0_sapna0as'):
            return False
        if not self.remove_rsc('grp_sap_NA0_sapna0as'):
            return False
        if not self._stop_resource('rsc_sapinst_NA0_ASCS00_sapna0as'):
            return False
        if not self.remove_rsc('rsc_sapinst_NA0_ASCS00_sapna0as'):
            return False
        if not self._stop_resource('rsc_fs_NA0_sapna0as'):
            return False
        if not self.remove_rsc('rsc_fs_NA0_sapna0as'):
            return False
        if not self._stop_resource('rsc_ip_NA0_sapna0as'):
            return False
        return self.remove_rsc('rsc_ip_NA0_sapna0as')

    def configuration_wizards_sap_central_instance(self):
        """Run the SAP Central Instance wizard and check its final success notification."""
        print("TEST: configuration_wizards_sap_central_instance: Run SAP Central Instance wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking SAP', [Xpath.WIZARDS_SAP])
        if not self.test_status or not self.click_on('SAP Central Instance'):
            return False
        self.check_and_click_by_xpath('while opening the SAP instance step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-ci.filesystem.device', '/dev/null')
        self.fill_value('sap-ci.filesystem.fstype', 'xfs')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on SAP Central Instance Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on SAP Central Instance Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: SAP Central Instance wizard did not complete successfully")
            return False
        print("INFO: SAP Central Instance wizard completed successfully")
        return True

    def configuration_wizards_sap_central_instance_cleanup(self):
        """Remove the group and three primitives created by the SAP Central wizard."""
        print("TEST: configuration_wizards_sap_central_instance_cleanup: Remove SAP Central wizard resources")
        if not self._stop_resource('grp_sap_NA0_sapna0ci'):
            return False
        if not self.remove_rsc('grp_sap_NA0_sapna0ci'):
            return False
        if not self._stop_resource('rsc_sapinst_NA0_DVEBMGS01_sapna0ci'):
            return False
        if not self.remove_rsc('rsc_sapinst_NA0_DVEBMGS01_sapna0ci'):
            return False
        if not self._stop_resource('rsc_fs_NA0_sapna0ci'):
            return False
        if not self.remove_rsc('rsc_fs_NA0_sapna0ci'):
            return False
        if not self._stop_resource('rsc_ip_NA0_sapna0ci'):
            return False
        return self.remove_rsc('rsc_ip_NA0_sapna0ci')

    def configuration_wizards_sap_database_instance(self):
        """Run the SAP Database Instance wizard and check its final success notification."""
        print("TEST: configuration_wizards_sap_database_instance: Run SAP Database Instance wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking SAP', [Xpath.WIZARDS_SAP])
        if not self.test_status or not self.click_on('SAP Database Instance'):
            return False
        self.check_and_click_by_xpath('while opening the SAP database step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-db.filesystem.device', '/dev/null')
        self.fill_value('sap-db.filesystem.fstype', 'xfs')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on SAP Database Instance Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on SAP Database Instance Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: SAP Database Instance wizard did not complete successfully")
            return False
        print("INFO: SAP Database Instance wizard completed successfully")
        return True

    def configuration_wizards_sap_database_instance_cleanup(self):
        """Remove the group and three primitives created by the SAP Database wizard."""
        print("TEST: configuration_wizards_sap_database_instance_cleanup: Remove SAP Database wizard resources")
        if not self.remove_rsc('rsc_sabdb_NA0'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_fs_NA0_sapna0db'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('grp_sapdb_NA0'):
            return False
        self.driver.refresh()
        return self.remove_rsc('rsc_ip_NA0_sapna0db')

    def configuration_wizards_sap_simple_stack(self):
        """Run the SAP SimpleStack Instance wizard and check its final success notification."""
        print("TEST: configuration_wizards_sap_simple_stack: Run SAP SimpleStack Instance wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking SAP', [Xpath.WIZARDS_SAP])
        if not self.test_status or not self.click_on('SAP SimpleStack Instance'):
            return False
        self.check_and_click_by_xpath('while opening the RAID step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the LVM step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-simple-stack.lvm.vg_access_mode', 'system_id')
        self.check_and_click_by_xpath('while opening the sapmnt filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-simple-stack.filesystem-sapmnt.device', '/dev/null')
        self.fill_value('sap-simple-stack.filesystem-sapmnt.fstype', 'xfs')
        self.check_and_click_by_xpath('while opening the /usr/sap filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-simple-stack.filesystem-usrsap.device', '/dev/null')
        self.fill_value('sap-simple-stack.filesystem-usrsap.fstype', 'xfs')
        self.check_and_click_by_xpath('while opening the SAP database step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the database virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the database filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-simple-stack.filesystem-db.device', '/dev/null')
        self.fill_value('sap-simple-stack.filesystem-db.fstype', 'xfs')
        self.check_and_click_by_xpath('while opening the ASCS instance step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the ASCS virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the Central Instance step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the Central Instance virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on SAP SimpleStack Instance Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on SAP SimpleStack Instance Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: SAP SimpleStack Instance wizard did not complete successfully")
            return False
        print("INFO: SAP SimpleStack Instance wizard completed successfully")
        return True

    def configuration_wizards_sap_simple_stack_cleanup(self):
        """Remove the primitives and group created by the SAP SimpleStack wizard."""
        print("TEST: configuration_wizards_sap_simple_stack_cleanup: Remove SAP SimpleStack wizard resources")
        if not self.remove_rsc('rsc_sapinst_NA0_ASCS00_sapna0as'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_sapinst_NA0_DVEBMGS01_sapna0ci'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_sabdb_NA0'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_ip_NA0_sapna0as'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_ip_NA0_sapna0ci'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_ip_NA0_sapna0db'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('raid1'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('lvm'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_fs_NA0_usrsap'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_fs_NA0_sapmnt'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('grp_sap_NA0'):
            return False
        self.driver.refresh()
        return self.remove_rsc('rsc_fs_NA0_sapna0db')

    def configuration_wizards_sap_simple_stack_plus(self):
        """Run the SAP SimpleStack+ Instance wizard and check its final success notification."""
        print("TEST: configuration_wizards_sap_simple_stack_plus: Run SAP SimpleStack+ Instance wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking SAP', [Xpath.WIZARDS_SAP])
        if not self.test_status or not self.click_on('SAP SimpleStack+ Instance'):
            return False
        self.check_and_click_by_xpath('while opening the RAID step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the LVM step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-simple-stack-plus.lvm.vg_access_mode', 'system_id')
        self.check_and_click_by_xpath('while opening the sapmnt filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-simple-stack-plus.filesystem-sapmnt.device', '/dev/null')
        self.fill_value('sap-simple-stack-plus.filesystem-sapmnt.fstype', 'xfs')
        self.check_and_click_by_xpath('while opening the /usr/sap filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-simple-stack-plus.filesystem-usrsap.device', '/dev/null')
        self.fill_value('sap-simple-stack-plus.filesystem-usrsap.fstype', 'xfs')
        self.check_and_click_by_xpath('while opening the SAP database step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the database virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the database filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-simple-stack-plus.filesystem-db.device', '/dev/null')
        self.fill_value('sap-simple-stack-plus.filesystem-db.fstype', 'xfs')
        self.check_and_click_by_xpath('while opening the ASCS instance step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the ASCS virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the ASCS filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-simple-stack-plus.filesystem-as.device', '/dev/null')
        self.fill_value('sap-simple-stack-plus.filesystem-as.fstype', 'xfs')
        self.check_and_click_by_xpath('while opening the Central Instance step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the Central Instance virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the Central Instance filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('sap-simple-stack-plus.filesystem-ci.device', '/dev/null')
        self.fill_value('sap-simple-stack-plus.filesystem-ci.fstype', 'xfs')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on SAP SimpleStack+ Instance Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on SAP SimpleStack+ Instance Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: SAP SimpleStack+ Instance wizard did not complete successfully")
            return False
        print("INFO: SAP SimpleStack+ Instance wizard completed successfully")
        return True

    def configuration_wizards_sap_simple_stack_plus_cleanup(self):
        """Remove the primitives and group created by the SAP SimpleStack+ wizard."""
        print("TEST: configuration_wizards_sap_simple_stack_plus_cleanup: Remove SAP SimpleStack+ wizard resources")
        if not self.remove_rsc('rsc_sapinst_NA0_ASCS00_sapna0as'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_sapinst_NA0_DVEBMGS01_sapna0ci'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_sabdb_NA0'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_ip_NA0_sapna0as'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_ip_NA0_sapna0ci'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_ip_NA0_sapna0db'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('raid1'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('lvm'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_fs_NA0_sapna0as'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_fs_NA0_sapna0ci'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('rsc_fs_NA0_sapmnt'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('grp_sap_NA0'):
            return False
        self.driver.refresh()
        return self.remove_rsc('rsc_fs_NA0_sapna0db')

    def configuration_wizards_server_apache(self):
        """Run the Apache Webserver wizard and check its final success notification."""
        print("TEST: configuration_wizards_server_apache: Run Apache Webserver wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking Server', [Xpath.WIZARDS_SERVER])
        if not self.test_status or not self.click_on('Apache Webserver'):
            return False
        self.fill_value('apache.id', 'apache1')
        self.check_and_click_by_xpath('while opening the virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('apache.virtual-ip.ip', '192.0.2.10')
        self.check_and_click_by_xpath('while opening the optional filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the optional database step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on Apache Webserver Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on Apache Webserver Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: Apache Webserver wizard did not complete successfully")
            return False
        print("INFO: Apache Webserver wizard completed successfully")
        return True

    def configuration_wizards_server_apache_cleanup(self):
        """Remove the resources created by the Apache Webserver wizard."""
        print("TEST: configuration_wizards_server_apache_cleanup: Remove Apache Webserver wizard resources")
        if not self._stop_resource('g-apache1'):
            return False
        if not self.remove_rsc('g-apache1'):
            return False
        if not self._stop_resource('apache1'):
            return False
        if not self.remove_rsc('apache1'):
            return False
        if not self._stop_resource('apache1-vip'):
            return False
        return self.remove_rsc('apache1-vip')

    def configuration_wizards_server_haproxy(self):
        """Run the HAProxy wizard and check its final success notification."""
        print("TEST: configuration_wizards_server_haproxy: Run HAProxy wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking Server', [Xpath.WIZARDS_SERVER])
        if not self.test_status or not self.click_on('HAProxy'):
            return False
        self.fill_value('haproxy.id', 'haproxy1')
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on HAProxy Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on HAProxy Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: HAProxy wizard did not complete successfully")
            return False
        print("INFO: HAProxy wizard completed successfully")
        return True

    def configuration_wizards_server_haproxy_cleanup(self):
        """Remove the primitive created by the HAProxy wizard."""
        print("TEST: configuration_wizards_server_haproxy_cleanup: Remove HAProxy wizard resource")
        return self.remove_rsc('haproxy1')

    def configuration_wizards_server_nginx(self):
        """Run the Nginx Webserver wizard and check its final success notification."""
        print("TEST: configuration_wizards_server_nginx: Run Nginx Webserver wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking Server', [Xpath.WIZARDS_SERVER])
        if not self.test_status or not self.click_on('Nginx Webserver'):
            return False
        self.fill_value('nginx.id', 'nginx1')
        self.check_and_click_by_xpath('while opening the virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('nginx.virtual-ip.ip', '192.0.2.10')
        self.check_and_click_by_xpath('while opening the optional filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.check_and_click_by_xpath('while opening the optional database step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on Nginx Webserver Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on Nginx Webserver Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: Nginx Webserver wizard did not complete successfully")
            return False
        print("INFO: Nginx Webserver wizard completed successfully")
        return True

    def configuration_wizards_server_nginx_cleanup(self):
        """Remove the resources created by the Nginx Webserver wizard."""
        print("TEST: configuration_wizards_server_nginx_cleanup: Remove Nginx Webserver wizard resources")
        if not self._stop_resource('g-nginx1'):
            return False
        if not self.remove_rsc('g-nginx1'):
            return False
        if not self._stop_resource('nginx1'):
            return False
        if not self.remove_rsc('nginx1'):
            return False
        if not self._stop_resource('nginx1-vip'):
            return False
        return self.remove_rsc('nginx1-vip')

    def configuration_wizards_system_cryptctl(self):
        """Run the A utility for setting up LUKS-based disk encryption wizard and check its final success notification."""
        print("TEST: configuration_wizards_system_cryptctl: Run A utility for setting up LUKS-based disk encryption wizard")
        self.click_if_major_version("15", 'configuration')
        if not self.click_on('Wizards'):
            return False
        self.check_and_click_by_xpath('while clicking System Management', [Xpath.WIZARDS_SYSTEM_MANAGEMENT])
        if not self.test_status or not self.click_on('A utility for setting up LUKS-based disk encryption'):
            return False
        self.fill_value('cryptctl.cert-path', '/etc/hawk/hawk.pem')
        self.fill_value('cryptctl.cert-key-path', '/etc/hawk/hawk.key')
        self.check_and_click_by_xpath('while opening the virtual IP step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('cryptctl.virtual-ip.ip', '192.0.2.10')
        self.check_and_click_by_xpath('while opening the filesystem step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        self.fill_value('cryptctl.filesystem.device', '/dev/null')
        self.fill_value('cryptctl.filesystem.fstype', 'xfs')
        self.check_and_click_by_xpath('while opening the cryptctl server step',
                                      ['//*[self::button or self::a][contains(@class, "next")]'])
        if not self.test_status:
            return False
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Verify"]')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on cryptctl Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.CSS_SELECTOR, 'input[name="submit"][value="Apply"]')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on cryptctl Wizard")
            return False
        elem.click()
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((
                    By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: cryptctl wizard did not complete successfully")
            return False
        print("INFO: cryptctl wizard completed successfully")
        return True

    def configuration_wizards_system_cryptctl_cleanup(self):
        """Remove the resources created by the cryptctl wizard."""
        print("TEST: configuration_wizards_system_cryptctl_cleanup: Remove cryptctl wizard resources")
        if not self.remove_rsc('group-cryptctl'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('cryptctl-server-service'):
            return False
        self.driver.refresh()
        if not self.remove_rsc('cryptctl-filesystem'):
            return False
        self.driver.refresh()
        return self.remove_rsc('cryptctl-vip')

    def configuration_wizards_basic_virtual_ip(self, virtual_ip, check_connection=True):
        '''
        Add virtual IP from the Wizard
        Args:
            virtual_ip (str): IP address
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: configuration_wizards_basic_virtual_ip: Add virtual IP from the Wizard")
        self.click_if_major_version("15", 'configuration')
        broadcast = str(ipaddress.IPv4Network(virtual_ip, False).broadcast_address)
        virtual_ip, netmask = virtual_ip.split('/')
        self.find_element(By.LINK_TEXT, 'Wizards').click()
        self.check_and_click_by_xpath('while clicking Basic', [Xpath.WIZARDS_BASIC])
        self.click_on('Virtual IP')
        self.fill_value('virtual-ip.id', 'vip')
        self.fill_value('virtual-ip.ip', virtual_ip)
        self.fill_value('virtual-ip.cidr_netmask', netmask)
        self.fill_value('virtual-ip.broadcast', broadcast)
        elem = self.find_element(By.NAME, 'submit')
        if not elem:
            print("ERROR: Couldn't find [Verify] button on Virtual IP Wizard")
            return False
        elem.click()
        time.sleep(3)
        elem = self.find_element(By.NAME, 'submit')
        if not elem:
            print("ERROR: Couldn't find [Apply] button on Virtual IP Wizard")
            return False
        elem.click()
        time.sleep(3)
        try:
            WebDriverWait(self.driver, 180 * self.timeout_scale).until(
                EC.visibility_of_element_located((By.CSS_SELECTOR, '.notifications .alert-success')))
        except TimeoutException:
            print("ERROR: Virtual IP wizard did not complete successfully")
            return False
        if not check_connection:
            return True
        return self._check_virtual_ip_connection(virtual_ip)

    def _check_virtual_ip_connection(self, virtual_ip):
        """Connect to Hawk through the applied virtual IP and restore the test address."""
        # Check that we can connect to the Wizard on the virtual IP
        old_addr = self.addr
        self.addr = virtual_ip
        self._close()
        time.sleep(10)
        self._connect()
        try:
            self._do_login()
        except WebDriverException:
            print("ERROR: Could not connect to virtual IP")
            # Reset address to old_addr so remaining tests can connect to HAWK
            self.addr = old_addr
            return False
        print("INFO: Successfully added virtual IP")
        # Reset address to old_addr
        self.addr = old_addr
        return True

    def configuration_wizards_basic_virtual_ip_cleanup(self):
        '''
        Remove virtual IP
        Returns:
            boolean: True for successful and False for failure
        '''
        print("TEST: configuration_wizards_basic_virtual_ip_cleanup: Remove virtual IP")
        return self.remove_rsc("vip")

    def monitoring_batch_status_node_fence(self, node):
        """Simulate node fencing in batch mode, review the event and discard it."""
        print("TEST: monitoring_batch_status_node_fence")
        if not self._enter_batch_mode():
            return False
        if not self.monitoring_status_node_fence(node):
            return False
        self.check_and_click_by_xpath("Cannot show the simulated fencing event", [
            '//*[@id="btn-show-batch"]'])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                lambda driver: f'node {node} unclean' in driver.find_element(
                    By.CSS_SELECTOR, '.batch-show-dialog').text)
        except TimeoutException:
            print("ERROR: The simulated node fencing event was not shown")
            return False
        self.check_and_click_by_xpath("Cannot discard simulated fencing", [
            '//div[contains(@class, "batch-show-dialog")]//button[contains(@class, "cancel")]',
            '//*[@id="btn-discard-batch"]', Xpath.COMMIT_BTN_DANGER])
        if not self.test_status:
            return False
        try:
            WebDriverWait(self.driver, 60 * self.timeout_scale).until(
                EC.url_contains('/cib/live'))
        except TimeoutException:
            print("ERROR: Discard did not return to live mode")
            return False
        return True

    def monitoring_status_node_fence(self, node):
        """Fence the explicitly selected second node from the primary web interface."""
        print(f"TEST: monitoring_status_node_fence: Fence {node}")
        if not node or node == NODE_NAME:
            print("ERROR: Refusing to fence the tested server")
            return False
        self.driver.refresh()
        self.check_and_click_by_xpath(f"Cannot fence node [{node}]", [
            Xpath.HREF_NODES,
            f'//*[@id="nodes"]//tr[td[normalize-space(.)="{node}"]]//button[contains(@class, "dropdown-toggle")]',
            f'//*[@id="nodes"]//tr[td[normalize-space(.)="{node}"]]//a[normalize-space(.)="Fence"]',
            Xpath.COMMIT_BTN_DANGER
        ])
        if self.test_status and self.verify_success():
            print(f"INFO: Successfully fenced node [{node}]")
            return True
        print(f"ERROR: Could not fence node [{node}]")
        return False
