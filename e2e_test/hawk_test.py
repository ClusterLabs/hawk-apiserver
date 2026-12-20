#!/usr/bin/python3
# Copyright (C) 2026 SUSE LLC
"""HAWK GUI interface Selenium test: tests hawk GUI with Selenium using firefox or chrome"""

import argparse
import ipaddress
import socket
import sys


from pyvirtualdisplay import Display

import hawk_test_driver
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
    parser.add_argument('--all', action='store_true',
                        help='Run all six live and batch test groups')
    parser.add_argument('--monitoring', action='store_true',
                        help='Run monitoring tests with their setup and cleanup')
    parser.add_argument('--troubleshooting', action='store_true',
                        help='Run troubleshooting tests')
    parser.add_argument('--configuration', action='store_true',
                        help='Run configuration tests')
    parser.add_argument('--monitoring-batch', action='store_true',
                        help='Run monitoring tests in batch mode')
    parser.add_argument('--troubleshooting-batch', action='store_true',
                        help='Run troubleshooting tests in batch mode')
    parser.add_argument('--configuration-batch', action='store_true',
                        help='Run configuration tests in batch mode')
    return parser.parse_args()


def run_monitoring(args, browser, results, ssh, test_version):
    """Run monitoring tests together with their primitive setup and cleanup."""
    cluster = 'Anderes'
    primitive = 'cool_primitive'
    browser.test('monitoring_status_fencing_maintenance_enable', results)
    ssh.verify_fencing_in_maintenance(results)
    browser.test('monitoring_status_fencing_maintenance_disable', results)
    browser.test('monitoring_status_node_utilization_add', results)
    browser.test('monitoring_status_node_details', results)
    browser.test('monitoring_status_node_utilization_delete', results)
    browser.test('monitoring_status_node_state_clear', results)
    browser.test('monitoring_status_node_maintenance_enable', results)
    ssh.verify_node_maintenance(results)
    browser.test('monitoring_status_node_maintenance_disable', results)
    browser.test('configuration_resources_primitive_add', results, primitive)
    ssh.verify_primitive(primitive, test_version, results)
    browser.test('monitoring_status_primitive_copy', results)
    browser.test('monitoring_status_primitive_rename', results)
    browser.test('monitoring_status_node_recent_events', results, primitive)
    browser.test('monitoring_status_primitive_delete', results, 'dummy_primitive')
    ssh.verify_primitive_removed('dummy_primitive', results)
    browser.test('monitoring_status_primitive_delete', results, primitive)
    ssh.verify_primitive_removed(primitive, results)
    browser.test('monitoring_dashboard_cluster_add', results, cluster)
    browser.test('monitoring_dashboard_cluster_delete', results, cluster)


def run_monitoring_batch(args, browser, results, ssh, test_version):
    """Run batch monitoring tests, reviewing and applying each change."""
    primitive = 'cool_primitive'
    browser.test('monitoring_batch_status_fencing_maintenance_enable', results, ssh)
    ssh.verify_fencing_in_maintenance(results)
    browser.test('monitoring_batch_status_fencing_maintenance_disable', results, ssh)
    browser.test('monitoring_batch_status_node_utilization_add', results, ssh)
    browser.test('monitoring_status_node_details', results)
    browser.test('monitoring_batch_status_node_utilization_delete', results, ssh)
    browser.test('monitoring_batch_status_node_maintenance_enable', results, ssh)
    ssh.verify_node_maintenance(results)
    browser.test('monitoring_batch_status_node_maintenance_disable', results, ssh)
    browser.test('monitoring_batch_resources_primitive_add', results, primitive, ssh)
    ssh.verify_primitive(primitive, test_version, results)
    browser.test('monitoring_batch_status_primitive_copy', results, ssh)
    browser.test('monitoring_batch_status_primitive_rename', results, ssh)
    browser.test('monitoring_status_node_recent_events', results, primitive)
    browser.test('monitoring_batch_status_primitive_delete', results, 'dummy_primitive', ssh)
    ssh.verify_primitive_removed('dummy_primitive', results)
    browser.test('monitoring_batch_status_primitive_delete', results, primitive, ssh)
    ssh.verify_primitive_removed(primitive, results)


def run_troubleshooting(args, browser, results, ssh, test_version):
    """Run history, reports and command log tests."""
    browser.test('troubleshooting_history_open', results)
    browser.test('troubleshooting_reports_generate', results)
    browser.test('troubleshooting_command_log_open', results)


def run_troubleshooting_batch(args, browser, results, ssh, test_version):
    """Check Command Log before and after discarding a batch change."""
    browser.test('troubleshooting_batch_command_log_open', results)


def run_configuration_batch(args, browser, results, ssh, test_version):
    """Run configuration tests in batch mode in dependency order."""
    primitive = 'cool_primitive'
    renamed_primitive = 'dummy_primitive'
    group = 'cool_group'
    clone = 'cool_clone'
    tag = 'fencing-sbd-tag'
    renamed_tag = 'dummy_primitive-tag'
    alert = 'dummy-alert'
    renamed_alert = 'renamed-alert'
    location = 'fencing-sbd-location'
    renamed_location = 'renamed-location'
    colocation = 'cool_colocation'
    order = 'cool_order'
    browser.test('configuration_batch_edit_show', results)
    browser.test('configuration_batch_edit_xml', results)
    browser.test('configuration_batch_edit_node_utilization_add', results, ssh)
    browser.test('configuration_batch_edit_show_updated', results)
    browser.test('configuration_batch_edit_xml_updated', results)
    browser.test('configuration_batch_edit_node_utilization_delete', results, ssh)
    browser.test('configuration_batch_edit_show_restored', results)
    browser.test('configuration_batch_edit_xml_restored', results)
    browser.test('configuration_batch_resources_primitive_add', results, primitive, ssh)
    browser.test('configuration_batch_edit_resources_primitive_update', results, primitive, ssh)
    browser.test('configuration_batch_edit_resources_primitive_rename', results, primitive, renamed_primitive, ssh)
    browser.test('configuration_batch_resources_group_add', results, group, ssh)
    browser.test('configuration_batch_edit_resources_group_delete', results, group, ssh)
    browser.test('configuration_batch_resources_clone_add', results, clone, ssh)
    browser.test('configuration_batch_edit_resources_clone_delete', results, clone, ssh)
    browser.test('configuration_batch_resources_tag_add', results, tag, ssh)
    browser.test('configuration_batch_edit_tags_tag_update', results, tag, ssh)
    browser.test('configuration_batch_edit_tags_tag_rename', results, tag, renamed_tag, ssh)
    browser.test('configuration_batch_edit_tags_tag_delete', results, renamed_tag, ssh)
    browser.test('configuration_batch_resources_alert_add', results, alert, ssh)
    browser.test('configuration_batch_edit_alerts_alert_update', results, alert, ssh)
    browser.test('configuration_batch_edit_alerts_alert_rename', results, alert, renamed_alert, ssh)
    browser.test('configuration_batch_edit_alerts_alert_delete', results, renamed_alert, ssh)
    browser.test('configuration_batch_edit_fencing_level_add', results, ssh)
    browser.test('configuration_batch_edit_fencing_level_update', results, ssh)
    browser.test('configuration_batch_edit_fencing_level_delete', results, ssh)
    browser.test('configuration_batch_constraints_location_add', results, location, ssh)
    browser.test('configuration_batch_edit_constraints_location_update', results, location, ssh)
    browser.test('configuration_batch_edit_constraints_location_rename', results, location, renamed_location, ssh)
    browser.test('configuration_batch_edit_constraints_location_delete', results, renamed_location, ssh)
    browser.test('configuration_batch_constraints_colocation_add', results, colocation, renamed_primitive, ssh)
    browser.test('configuration_batch_edit_constraints_colocation_delete', results, colocation, ssh)
    browser.test('configuration_batch_constraints_order_add', results, order, renamed_primitive, ssh)
    browser.test('configuration_batch_edit_constraints_order_delete', results, order, ssh)
    browser.test('configuration_batch_edit_resources_primitive_delete', results, renamed_primitive, ssh)
    browser.test('configuration_batch_wizards_basic_email', results, ssh)
    browser.test('configuration_batch_wizards_basic_email_cleanup', results, ssh)
    if args.virtual_ip:
        browser.test('configuration_batch_wizards_basic_virtual_ip', results, args.virtual_ip, ssh)
        browser.test('configuration_batch_wizards_basic_virtual_ip_cleanup', results, ssh)
    else:
        results.set_test_status('configuration_batch_wizards_basic_virtual_ip', 'skipped')
        results.set_test_status('configuration_batch_wizards_basic_virtual_ip_cleanup', 'skipped')
    browser.test('configuration_batch_wizards_db_mysql', results, ssh)
    browser.test('configuration_batch_wizards_db_mysql_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_db_db2', results, ssh)
    browser.test('configuration_batch_wizards_db_db2_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_db_oracle', results, ssh)
    browser.test('configuration_batch_wizards_db_oracle_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_fencing_libvirt', results, ssh)
    browser.test('configuration_batch_wizards_fencing_libvirt_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_fencing_sbd', results, ssh)
    browser.test('configuration_batch_wizards_fencing_sbd_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_fencing_vcenter_rest', results, ssh)
    browser.test('configuration_batch_cluster_fencing_disable', results, ssh)
    browser.test('configuration_batch_wizards_fencing_vcenter_rest_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_filesystem_mount_point', results, ssh)
    browser.test('configuration_batch_wizards_filesystem_mount_point_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_filesystem_gfs2', results, ssh)
    browser.test('configuration_batch_wizards_filesystem_gfs2_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_filesystem_lvm_drbd', results, ssh)
    browser.test('configuration_batch_wizards_filesystem_lvm_drbd_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_filesystem_raid_lvm', results, ssh)
    browser.test('configuration_batch_wizards_filesystem_raid_lvm_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_nfs_exportfs', results, ssh)
    browser.test('configuration_batch_wizards_nfs_exportfs_cleanup', results, ssh)
    browser.test('configuration_wizards_filesystem_mount_point', results)
    browser.test('configuration_batch_wizards_nfs_server', results, ssh)
    browser.test('configuration_batch_wizards_nfs_server_cleanup', results, ssh)
    browser.test('configuration_wizards_filesystem_mount_point_cleanup', results)
    browser.test('configuration_batch_wizards_sap_ascs', results, ssh)
    browser.test('configuration_batch_wizards_sap_ascs_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_sap_central_instance', results, ssh)
    browser.test('configuration_batch_wizards_sap_central_instance_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_sap_database_instance', results, ssh)
    browser.test('configuration_batch_wizards_sap_database_instance_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_server_apache', results, ssh)
    browser.test('configuration_batch_wizards_server_apache_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_server_haproxy', results, ssh)
    browser.test('configuration_batch_wizards_server_haproxy_cleanup', results, ssh)
    browser.test('configuration_batch_wizards_server_nginx', results, ssh)
    browser.test('configuration_batch_wizards_server_nginx_cleanup', results, ssh)


def run_configuration(args, browser, results, ssh, test_version):
    """Run configuration tests in dependency order."""
    primitive = 'cool_primitive'
    renamed_primitive = 'dummy_primitive'
    clone = 'cool_clone'
    group = 'cool_group'
    tag = 'fencing-sbd-tag'
    renamed_tag = 'dummy_primitive-tag'
    alert = 'dummy-alert'
    renamed_alert = 'renamed-alert'
    location = 'fencing-sbd-location'
    renamed_location = 'renamed-location'
    colocation = 'cool_colocation'
    order = 'cool_order'
    browser.test('configuration_resources_primitive_add', results, primitive, 'Stopped')
    browser.test('configuration_edit_resources_primitive_update', results, primitive)
    browser.test('configuration_edit_resources_primitive_rename', results, primitive, renamed_primitive)
    browser.test('configuration_resources_group_add', results, group)
    browser.test('configuration_edit_resources_group_delete', results, group)
    browser.test('configuration_resources_clone_add', results, clone)
    browser.test('configuration_edit_resources_clone_delete', results, clone)
    browser.test('configuration_resources_tag_add', results, tag)
    browser.test('configuration_edit_tags_tag_update', results, tag)
    browser.test('configuration_edit_tags_tag_rename', results, tag, renamed_tag)
    browser.test('configuration_edit_tags_tag_delete', results, renamed_tag)
    browser.test('configuration_resources_alert_add', results, alert)
    browser.test('configuration_edit_alerts_alert_update', results, alert)
    browser.test('configuration_edit_alerts_alert_rename', results, alert, renamed_alert)
    browser.test('configuration_edit_alerts_alert_delete', results, renamed_alert)
    browser.test('configuration_edit_fencing_level_add', results, ssh)
    browser.test('configuration_edit_fencing_level_update', results)
    browser.test('configuration_edit_fencing_level_delete', results, ssh)
    browser.test('configuration_constraints_location_add', results, location)
    browser.test('configuration_edit_constraints_location_update', results, location)
    browser.test('configuration_edit_constraints_location_rename', results, location, renamed_location)
    browser.test('configuration_edit_constraints_location_delete', results, renamed_location)
    browser.test('configuration_constraints_colocation_add', results, colocation, renamed_primitive)
    browser.test('configuration_edit_constraints_colocation_delete', results, colocation)
    browser.test('configuration_edit_node_utilization_add', results)
    browser.test('configuration_edit_node_utilization_delete', results)
    browser.test('configuration_constraints_order_add', results, order, renamed_primitive)
    browser.test('configuration_edit_constraints_order_delete', results, order)
    browser.test('configuration_edit_resources_primitive_delete', results, renamed_primitive)
    browser.test('configuration_wizards_basic_health', results)
    browser.test('configuration_wizards_basic_email', results)
    browser.test('configuration_wizards_basic_email_cleanup', results)
    if args.virtual_ip:
        browser.test('configuration_wizards_basic_virtual_ip', results, args.virtual_ip)
        browser.test('configuration_wizards_basic_virtual_ip_cleanup', results)
    else:
        results.set_test_status('configuration_wizards_basic_virtual_ip', 'skipped')
        results.set_test_status('configuration_wizards_basic_virtual_ip_cleanup', 'skipped')
    browser.test('configuration_wizards_db_mysql', results)
    browser.test('configuration_wizards_db_mysql_cleanup', results)
    browser.test('configuration_wizards_db_db2', results)
    browser.test('configuration_wizards_db_db2_cleanup', results)
    browser.test('configuration_wizards_db_oracle', results)
    browser.test('configuration_wizards_db_oracle_cleanup', results)
    browser.test('configuration_wizards_fencing_libvirt', results)
    browser.test('configuration_wizards_fencing_libvirt_cleanup', results)
    browser.test('configuration_wizards_fencing_sbd', results)
    browser.test('configuration_wizards_fencing_sbd_cleanup', results)
    browser.test('configuration_wizards_fencing_vcenter_rest', results, ssh)
    browser.test('configuration_wizards_fencing_vcenter_rest_cleanup', results, ssh)
    results.set_test_status('configuration_wizards_filesystem_drbd', 'skipped')
    results.set_test_status('configuration_wizards_filesystem_drbd_cleanup', 'skipped')
    browser.test('configuration_wizards_filesystem_mount_point', results)
    browser.test('configuration_wizards_filesystem_mount_point_cleanup', results)
    browser.test('configuration_wizards_filesystem_gfs2', results)
    browser.test('configuration_wizards_filesystem_gfs2_cleanup', results)
    results.set_test_status('configuration_wizards_filesystem_lvm_drbd', 'skipped')
    results.set_test_status('configuration_wizards_filesystem_lvm_drbd_cleanup', 'skipped')
    results.set_test_status('configuration_wizards_filesystem_raid_lvm', 'skipped')
    results.set_test_status('configuration_wizards_filesystem_raid_lvm_cleanup', 'skipped')
    browser.test('configuration_wizards_nfs_exportfs', results)
    browser.test('configuration_wizards_nfs_exportfs_cleanup', results)
    browser.test('configuration_wizards_filesystem_mount_point', results)
    browser.test('configuration_wizards_nfs_server', results)
    browser.test('configuration_wizards_nfs_server_cleanup', results)
    browser.test('configuration_wizards_filesystem_mount_point_cleanup', results)
    results.set_test_status('configuration_wizards_nfs_server_lvm_drbd', 'skipped')
    results.set_test_status('configuration_wizards_nfs_server_lvm_drbd_cleanup', 'skipped')
    browser.test('configuration_wizards_sap_ascs', results)
    browser.test('configuration_wizards_sap_ascs_cleanup', results)
    browser.test('configuration_wizards_sap_central_instance', results)
    browser.test('configuration_wizards_sap_central_instance_cleanup', results)
    browser.test('configuration_wizards_sap_database_instance', results)
    browser.test('configuration_wizards_sap_database_instance_cleanup', results)
    # These wizards need the crmsh LVM script updated from volgrpname to vgname.
    results.set_test_status('configuration_wizards_sap_simple_stack', 'skipped')
    results.set_test_status('configuration_wizards_sap_simple_stack_cleanup', 'skipped')
    results.set_test_status('configuration_wizards_sap_simple_stack_plus', 'skipped')
    results.set_test_status('configuration_wizards_sap_simple_stack_plus_cleanup', 'skipped')
    browser.test('configuration_wizards_server_apache', results)
    browser.test('configuration_wizards_server_apache_cleanup', results)
    browser.test('configuration_wizards_server_haproxy', results)
    browser.test('configuration_wizards_server_haproxy_cleanup', results)
    browser.test('configuration_wizards_server_nginx', results)
    browser.test('configuration_wizards_server_nginx_cleanup', results)
    results.set_test_status('configuration_wizards_system_cryptctl', 'skipped')
    results.set_test_status('configuration_wizards_system_cryptctl_cleanup', 'skipped')
    browser.test('configuration_edit_show', results)
    browser.test('configuration_edit_xml', results)
    browser.test('configuration_edit_node_utilization_add', results)
    browser.test('configuration_edit_show_updated', results)
    browser.test('configuration_edit_xml_updated', results)
    browser.test('configuration_edit_node_utilization_delete', results)
    browser.test('configuration_edit_show_restored', results)
    browser.test('configuration_edit_xml_restored', results)
    browser.test('configuration_cluster_options_check', results, ssh)
    browser.test('configuration_cluster_acl_enable', results)
    browser.test('configuration_roles_role_add', results)
    browser.test('configuration_roles_role_update', results)
    browser.test('configuration_roles_role_add', results, 'dummy-role2')
    browser.test('configuration_targets_target_add', results)
    browser.test('configuration_targets_target_update', results)
    browser.test('configuration_targets_target_delete', results)
    browser.test('configuration_roles_role_delete', results)
    browser.test('configuration_roles_role_delete', results, 'dummy-role2')
    browser.test('configuration_edit_tabs_open', results)
    if args.slave:
        browser.addr = args.slave
        browser.test('monitoring_status_node_fence', results)
    else:
        results.set_test_status('monitoring_status_node_fence', 'skipped')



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
    node_name = ssh.get_cluster_conf_ssh_output('crm_node --name')
    if not node_name or not node_name.strip():
        print("ERROR: Couldn't determine the tested server's cluster node name")
        return 1
    hawk_test_driver.NODE_NAME = node_name.strip()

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

    runners = {'monitoring': run_monitoring,
               'monitoring_batch': run_monitoring_batch,
               'troubleshooting': run_troubleshooting,
               'troubleshooting_batch': run_troubleshooting_batch,
               'configuration': run_configuration,
               'configuration_batch': run_configuration_batch}
    selected_groups = [group for group in runners if getattr(args, group)]
    if args.all:
        selected_groups = list(runners)
    elif not selected_groups:
        selected_groups = ['monitoring', 'troubleshooting', 'configuration']

    selected_tests = set()
    if 'monitoring' in selected_groups:
        selected_tests.update(name for name in results.my_tests
                              if name.startswith(('monitoring_', 'verify_'))
                              and not name.startswith(('monitoring_batch_', 'verify_batch_')))
        selected_tests.discard('monitoring_status_node_fence')
        selected_tests.add('configuration_resources_primitive_add')
    if 'monitoring_batch' in selected_groups:
        selected_tests.update(name for name in results.my_tests
                              if name.startswith('monitoring_batch_'))
        selected_tests.update(('verify_fencing_in_maintenance', 'verify_node_maintenance',
                               'verify_primitive', 'verify_primitive_removed',
                               'monitoring_status_node_details', 'monitoring_status_node_recent_events'))
    if 'troubleshooting' in selected_groups:
        selected_tests.update(name for name in results.my_tests
                              if name.startswith('troubleshooting_')
                              and not name.startswith('troubleshooting_batch_'))
    if 'troubleshooting_batch' in selected_groups:
        selected_tests.add('troubleshooting_batch_command_log_open')
    if 'configuration' in selected_groups:
        selected_tests.update(name for name in results.my_tests
                              if name.startswith('configuration_')
                              and not name.startswith('configuration_batch_'))
        selected_tests.add('monitoring_status_node_fence')
    if 'configuration_batch' in selected_groups:
        selected_tests.update(name for name in results.my_tests
                              if name.startswith('configuration_batch_'))
        selected_tests.update(('configuration_wizards_filesystem_mount_point',
                               'configuration_wizards_filesystem_mount_point_cleanup'))
    for name in results.my_tests:
        if name not in selected_tests:
            results.set_test_status(name, 'skipped')

    for group in selected_groups:
        print(f"Running {group.replace('_', ' ')} tests")
        runners[group](args, browser, results, ssh, test_version)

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
