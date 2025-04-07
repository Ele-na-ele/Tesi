import configparser
import json
import subprocess

from http_server.DBDevices import Devices
from http_server.DBTests import DBTests

config_file = "/opt/mulini/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
db_file = config["DB"]["DBFile"]
data_dir = config["DATA"]["DataDirectory"]


########TO CHECK FOR INTEGRATION######
###The MAC address of the phone is static in the configuration file
###The device information are statically stored in the database


def exec(test_info):
    step_number = test_info.get("step_number")
    if step_number == 0:
        check_smartphone_connectivity(test_info)
    elif step_number == 1:
        start_capture(test_info)
    elif step_number == 2:
        ##start_capture(test_info)
        return "TODO"
    # ....


def check_smartphone_connectivity(test_info):
    """
    Ask user for connecting the smartphone to the same network
    """

    print("Step 0 of Local Connectivity: Started")
    step_number = test_info["step_number"]
    instance_id = test_info["instance_id"]
    status = test_info["status"]

    next_step_number = step_number + 1
    next_status = "waiting"
    next_input_data = {}



    # get the device interface and ip address
    dev_id = test_info["device_id"]
    dbd = Devices()
    dbd.connectDB(db_file)
    dev_info = dbd.get_device_info(device_id=dev_id)
    dbd.disconnectDB()

    device_interface = dev_info['interface']

    next_output_data = {"return_code": "success", "step_number": next_step_number, "step_results": {},
                        "output_for_user": {"step_type": "interactive",
                                            "msg": "Connect the smartphone to the network:" + device_interface}}

    dbt = DBTests()
    dbt.connectDB(db_file)
    dbt.update_test_info(instance_id=instance_id, status=next_status, step_number=next_step_number,
                         input_data=json.dumps(next_input_data), output_data=json.dumps(next_output_data))
    dbt.disconnectDB()

    print("Step 0 of Local Connectivity: Finished")

    return


def start_capture(test_info):
    print("Step 1 of Local Connectivity: Started")
    """
    Starts the local connectivity test by setting firewall rules, running tshark, and capturing network traffic.
    """
    step_number = test_info["step_number"]
    instance_id = test_info["instance_id"]
    status = test_info["status"]

    next_step_number = step_number
    next_status = status
    next_input_data = {}
    next_output_data = {}
    try:

        dev_id = test_info["device_id"]
        test_type = test_info["test_type"]
        input_data = json.loads(test_info["input_data"])
        user_data = input_data.get("user_data", {})  # do stuff if needed

        # get the device interface and ip address
        dbd = Devices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(dbd)
        dbd.disconnectDB()

        device_interface = dev_info['interface']
        wan_interface = config["DHCP"]["WAN"]
        device_ip = dev_info['ip']
        device_mac = dev_info['mac']
        smartphone_mac = config["TESTS"]["DefaultSmartphoneMac"]
        pcap_name = f"{data_dir}/test_{test_type}_{dev_id}_{instance_id}.pcap"

        if not device_interface or not wan_interface or not device_ip or not device_mac:
            raise ValueError("Missing required parameters: device_interface, wan_interface, device_ip, device_mac")

        # Set firewall rules to block cloud connectivity and allow only local traffic
        ip_tables_cmd1 = f"sudo iptables -I FORWARD 1 -i {device_interface} -o {wan_interface} -m mac --mac-source {device_mac} -j DROP"
        subprocess.run(ip_tables_cmd1, shell=True, check=True)
        ip_tables_cmd2 = f"sudo iptables -I FORWARD 2 -i {wan_interface} -o {device_interface} -j DROP -d {device_ip}"
        subprocess.run(ip_tables_cmd2, shell=True, check=True)

        # Start tshark capture
        tshark_filter = f"\"(ether src  {device_mac} and ether dst {smartphone_mac}) or (ether dst {device_mac} and ether src {smartphone_mac})\""

        tshark_cmd = f"sudo tshark -i {device_interface} -f {tshark_filter} -w {pcap_name}"
        tshark_proc = subprocess.Popen(tshark_cmd, shell=True)
        tshark_pid = tshark_proc.pid

        next_status = "waiting"
        next_input_data = {
            "tshark_pid": tshark_pid,
            "pcap_name": pcap_name
        }
        next_step_number = next_step_number + 1;
        next_output_data = {"return_code": "success", "step_number": next_step_number, "step_results": {},
                            "output_for_user": {"step_type": "interactive", "msg": "Open the app and BLABLABLA"}}

    except Exception as e:
        print(e)
        next_output_data = {"return_code": "failed", "step_number": next_step_number,
                            "user_data": {"msg": "", "step_results": {}}}

    # update the test status in the database
    dbt = DBTests()
    dbt.connectDB(db_file)
    dbt.update_test_info(instance_id=instance_id, status=next_status, step_number=next_step_number,
                         input_data=json.dumps(next_input_data), output_data=json.dumps(next_output_data))
    dbt.disconnectDB()
    print("Step 1 of Local Connectivity: Finished")
    return


'''
def stop_sample_test(test_info):
    instance_id = test_info["instance_id"]
    dev_id = test_info["device_id"]
    test_type = test_info["test_type"]
    status = test_info["status"]
    step_number = test_info["step_number"]
    input_data = json.loads(test_info["input_data"])
    user_data = input_data.get("user_data", {})

    pcap_name = input_data.get("pcap_name", None)
    pid = input_data.get("tshark_pid", None)

    # stop the tshark capture
    shell = Shell()
    # stop the tshark and return the pid
    shell.execute(f"sudo kill {pid}")
    # store input_data for the next step

    # analyze the pcap
    # for now we just count the number of packets in the file

    num_packets = Shell.execute(f"sudo tshark -r {pcap_name} | wc -l")
    # store the number of packets in the db
    num_packets = int(num_packets)
    output_data = {"status": "success", "result": num_packets}

    # update the test status in the database
    dbt = DBTests()
    dbt.connectDB(db_file)
    dbt.update_test_status(instance_id, "complete", step_number=step_number, input_data=json.dumps({}),
                           output_data=json.dumps(output_data))
    dbt.disconnectDB()
    return
'''
