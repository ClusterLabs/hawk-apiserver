#!/usr/bin/python3
# Copyright (C) 2026 SUSE LLC
"""HAWK GUI interface Selenium test: tests hawk GUI with Selenium using firefox or chrome"""

import argparse
import ipaddress
import socket
import sys


from pyvirtualdisplay import Display

from hawk_test_driver import HawkTestDriver
from hawk_test_results import ResultSet
from hawk_test_ssh import HawkTestSSH


def hostname(string):
    '''
    Check if the input string as hostname is reachable
    Args:
        string (str): input destination
    Return:
        string (str) or None
    Raises:
        ArgumentTypeError: via socket.gaierror: [Errno -2] Name or service not known
    '''
    try:
        socket.getaddrinfo(string, 1)
        return string
    except socket.gaierror:
        raise argparse.ArgumentTypeError(f"Unknown host: {string}")  # pylint: disable=raise-missing-from


def cidr_address(string):
    '''
    Check if the input string is IP address format
    Args:
       string (str): input destination
    Return:
       string (str) or None
    Raises:
       ArgumentTypeError: via ValueError if address does not represent a valid IPv4 or IPv6 address
    '''
    try:
        ipaddress.ip_network(string, False)
        return string
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid CIDR address: {string}") from exc


def port(string):
    '''
    Check if the input string is digit and valid port number
    Args:
        string (str): input port number
    Return:
        string (str)
    Raises:
        ArgumentTypeError: via ValueError
    '''
    if string.isdigit() and 1 <= int(string) <= 65535:
        return string
    raise argparse.ArgumentTypeError(f"Invalid port number: {string}") from ValueError


def parse_args():
    '''
    Set arguments for ArgumentParser
    Return:
         argparse.Namespace object
    '''
    parser = argparse.ArgumentParser(description='HAWK GUI interface Selenium test')
    parser.add_argument('-b', '--browser', default='firefox', choices=['firefox', 'chrome', 'chromium'],
                        help='Browser to use in the test')
    parser.add_argument('-H', '--host', default='localhost', type=hostname,
                        help='Host or IP address where HAWK is running')
    parser.add_argument('-S', '--slave', type=hostname,
                        help='Host or IP address of the slave')
    parser.add_argument('-I', '--virtual-ip', type=cidr_address,
                        help='Virtual IP address in CIDR notation')
    parser.add_argument('-P', '--port', default='7630', type=port,
                        help='TCP port where HAWK is running')
    parser.add_argument('-s', '--secret',
                        help='root SSH Password of the HAWK node')
    parser.add_argument('-r', '--results',
                        help='Generate hawk_test.results file')
    parser.add_argument('--xvfb', action='store_true',
                        help='Use Xvfb. Headless mode')
    args = parser.parse_args()
    return args


def main():
    '''
    Main test functions
    '''
    args = parse_args()

    if args.xvfb:
        global DISPLAY  # pylint: disable=global-statement
        DISPLAY = Display()
        DISPLAY.start()

    # Initialize results set
    results = ResultSet()
    results.add_ssh_tests()

    # Establish SSH connection to verify status
    ssh = HawkTestSSH(args.host, args.secret)

    # Get VERSION_ID from /etc/os-release
    _, out, err = ssh.ssh.exec_command('cat /etc/os-release')
    lines = out.read().decode('utf-8').splitlines()
    osrel = {k: v[1:-1] for (k, v) in [line.split('=') for line in lines if '=' in line]}
    if 'VERSION_ID' in osrel:
        test_version = osrel['VERSION_ID']
    else:
        raise ValueError("Unkown OS version")
    print(f"Test OS Version is {test_version}")

    # Create driver instance
    browser = HawkTestDriver(addr=args.host, port=args.port,
                             browser=args.browser, headless=args.xvfb,
                             version=test_version)

    # Resources to create
    cluster = 'Anderes'
    primitive = 'cool_primitive'
    clone = 'cool_clone'
    group = 'cool_group'
    tag = 'fencing-sbd-tag'
    alert = 'dummy-alert'
    location = 'fencing-sbd-location'
    colocation = 'cool_colocation'
    order = 'cool_order'

    # Tests to perform
    browser.test('test_set_fencing_maintenance', results)
    ssh.verify_fencing_in_maintenance(results)
    browser.test('test_disable_fencing_maintenance', results)
    browser.test('test_view_details_first_node', results)
    browser.test('test_clear_state_first_node', results)
    browser.test('test_set_first_node_maintenance', results)
    ssh.verify_node_maintenance(results)
    browser.test('test_disable_maintenance_first_node', results)
    browser.test('test_add_new_cluster', results, cluster)
    browser.test('test_remove_cluster', results, cluster)
    browser.test('test_click_on_history', results)
    browser.test('test_generate_report', results)
    browser.test('test_click_on_command_log', results)
    browser.test('test_add_primitive', results, primitive)
    ssh.verify_primitive(primitive, test_version, results)
    browser.test('test_copy_primitive', results)
    browser.test('test_rename_primitive', results)
    browser.test('test_delete_primitive', results)
    browser.test('test_remove_primitive', results, primitive)
    ssh.verify_primitive_removed(primitive, results)
    browser.test('test_add_group', results, group)
    browser.test('test_remove_group', results, group)
    browser.test('test_add_clone', results, clone)
    browser.test('test_remove_clone', results, clone)
    browser.test('test_add_tag', results, tag)
    browser.test('test_remove_tag', results, tag)
    browser.test('test_add_alert', results, alert)
    browser.test('test_remove_alert', results, alert)
    browser.test('test_add_location', results, location, ssh)
    browser.test('test_remove_location', results, location)
    browser.test('test_add_primitive', results, primitive)
    browser.test('test_add_colocation', results, colocation)
    browser.test('test_remove_colocation', results, colocation)
    browser.test('test_add_order', results, order)
    browser.test('test_remove_order', results, order)
    browser.test('test_remove_primitive', results, primitive)
    browser.test('test_basic_wizard_verify_health_and_configuration', results)
    browser.test('test_basic_wizard_email', results)
    browser.test('test_remove_email', results)
    if args.virtual_ip:
        browser.test('test_basic_wizard_virtual_ip', results, args.virtual_ip)
        browser.test('test_remove_virtual_ip', results)
    else:
        results.set_test_status('test_basic_wizard_virtual_ip', 'skipped')
        results.set_test_status('test_remove_virtual_ip', 'skipped')
    browser.test('test_db_wizard_mysql', results)
    browser.test('test_remove_mysql', results)
    browser.test('test_db_wizard_imddb2', results)
    browser.test('test_remove_imddb2', results)
    browser.test('test_db_wizard_oracle', results)
    browser.test('test_remove_oracle', results)
    browser.test('test_fencing_wizard_libvirt', results, ssh)
    browser.test('test_remove_libvirt', results, ssh)
    browser.test('test_fencing_wizard_sbd', results)
    browser.test('test_remove_sbd', results)
    browser.test('test_fencing_wizard_vcenter_rest', results, ssh)
    browser.test('test_remove_vcenter_rest', results, ssh)
    results.set_test_status('test_filesystem_wizard_drbd', 'skipped')
    results.set_test_status('test_remove_drbd', 'skipped')
    browser.test('test_filesystem_wizard_mount_point', results)
    browser.test('test_remove_filesystem', results)
    browser.test('test_filesystem_wizard_gfs2', results)
    browser.test('test_remove_gfs2', results)
    results.set_test_status('test_filesystem_wizard_lvm_drbd', 'skipped')
    results.set_test_status('test_remove_lvm_drbd', 'skipped')
    results.set_test_status('test_filesystem_wizard_raid_lvm', 'skipped')
    results.set_test_status('test_remove_raid_lvm', 'skipped')
    browser.test('test_nfs_wizard_exportfs', results)
    browser.test('test_remove_exportfs', results)
    browser.test('test_filesystem_wizard_mount_point', results)
    browser.test('test_nfs_wizard_server', results)
    browser.test('test_remove_nfs_server', results)
    browser.test('test_remove_filesystem', results)
    results.set_test_status('test_nfs_wizard_server_lvm_drbd', 'skipped')
    results.set_test_status('test_remove_nfs_server_lvm_drbd', 'skipped')
    browser.test('test_sap_wizard_ascs', results)
    browser.test('test_remove_sap_ascs', results)
    browser.test('test_sap_wizard_central_instance', results)
    browser.test('test_remove_sap_central_instance', results)
    browser.test('test_sap_wizard_database_instance', results)
    browser.test('test_remove_sap_database_instance', results)
    # These wizards need the crmsh LVM script updated from volgrpname to vgname.
    results.set_test_status('test_sap_wizard_simple_stack', 'skipped')
    results.set_test_status('test_remove_sap_simple_stack', 'skipped')
    results.set_test_status('test_sap_wizard_simple_stack_plus', 'skipped')
    results.set_test_status('test_remove_sap_simple_stack_plus', 'skipped')
    browser.test('test_server_wizard_apache', results)
    browser.test('test_remove_apache', results)
    browser.test('test_server_wizard_haproxy', results)
    browser.test('test_remove_haproxy', results)
    browser.test('test_server_wizard_nginx', results)
    browser.test('test_remove_nginx', results)
    results.set_test_status('test_system_wizard_cryptctl', 'skipped')
    results.set_test_status('test_remove_cryptctl', 'skipped')
    browser.test('test_check_cluster_configuration', results, ssh)
    browser.test('test_edit_current_node', results, ssh)
    browser.test('test_remove_current_node_attribute', results, ssh)
    browser.test('test_click_around_edit_conf', results)
    if args.slave:
        browser.addr = args.slave
        browser.test('test_fencing', results)
    else:
        results.set_test_status('test_fencing', 'skipped')

    # Save results if run with -r or --results
    if args.results:
        results.logresults(args.results)

    return results.get_failed_tests_total()


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings(action='ignore', module='.*paramiko.*')

    DISPLAY = None
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        if DISPLAY is not None:
            DISPLAY.stop()
        sys.exit(1)
    finally:
        if DISPLAY is not None:
            DISPLAY.stop()
