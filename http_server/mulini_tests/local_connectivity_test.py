import configparser
import json
import os
import subprocess
import traceback
import shutil  # Import necessario per sovrascrivere il file originale
import datetime

import psutil
import pyshark
from utils import get_wan_interface_iproute
from DBDevices import DBDevices
from DBTests import DBTests

config_file = "/opt/mulini/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
try:
    basic_folder = config['GENERAL']['BasicFolder']
except KeyError:
    basic_folder = os.path.dirname(os.path.abspath(__file__))
    
db_file = basic_folder + "/" + config['DB']['DBFile']
data_dir = basic_folder + "/data"


########TO CHECK FOR INTEGRATION######
###The MAC address of the phone is static in the configuration file
###The device information are statically stored in the database


def is_tshark_process(pid):
    try:
        result = subprocess.run(
            ["ps", "-p", str(pid), "-o", "comm="],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        process_name = result.stdout.strip()
        return process_name == "tshark"
    except Exception as e:
        print(f"Error: {e}")
        return False


def rule_exists(rule_str):
    """Check if a rule string already exists in iptables-save output."""
    ###DOES NOT WORK
    try:
        # Run iptables-save with sudo and capture the output
        result = subprocess.run(
            "sudo iptables-save", shell=True, capture_output=True, text=True, check=True
        )

        # Split the output into lines and normalize by stripping leading/trailing spaces
        rules = result.stdout.splitlines()
        normalized_rule_str = ' '.join(rule_str.split())

        for rule in rules:
            # Normalize each rule from iptables-save by stripping spaces
            normalized_rule = ' '.join(rule.split())
            if normalized_rule_str == normalized_rule:
                return True

        return False

    except subprocess.CalledProcessError as e:
        print(f"Error occurred: {e}")
        return False


def set_firewall_rules(device_interface, wan_interface, device_mac, device_ip):
    # Define the rule strings in iptables-save format (starts with -A)
    rule1_str = f"-A FORWARD -i {device_interface} -o {wan_interface} -m mac --mac-source {device_mac} -j DROP"
    rule2_str = f"-A FORWARD -i {wan_interface} -o {device_interface} -d {device_ip} -j DROP"

    # If rule doesn't exist, insert it in desired position
    if not rule_exists(rule1_str):
        cmd1 = f"sudo iptables -I FORWARD 1 -i {device_interface} -o {wan_interface} -m mac --mac-source {device_mac} -j DROP"
        subprocess.run(cmd1, shell=True, check=True)
        print("Rule 1 inserted.")
    else:
        print("Rule 1 already exists, skipping.")

    if not rule_exists(rule2_str):
        cmd2 = f"sudo iptables -I FORWARD 2 -i {wan_interface} -o {device_interface} -j DROP -d {device_ip}"
        subprocess.run(cmd2, shell=True, check=True)
        print("Rule 2 inserted.")
    else:
        print("Rule 2 already exists, skipping.")


def analyze_pcap(pcap_file):
    """
    Analyzes the captured pcap file to determine local connectivity.
    If the file is corrupted, attempts to repair it using editcap.
    """
    try:
        # Verifica se il file è leggibile con pyshark
        capture_pcap = pyshark.FileCapture(pcap_file)
    except FileNotFoundError:
        raise FileNotFoundError(f"PCAP file '{pcap_file}' not found.")
    except Exception as e:
        print(f"Error opening pcap file: {e}")
        print("Attempting to repair the pcap file using editcap...")

        # Prova a riparare il file con editcap
        repaired_file = f"{pcap_file}.repaired"
        editcap_cmd = ["editcap", pcap_file, repaired_file]
        try:
            subprocess.run(editcap_cmd, check=True)
            print(f"PCAP file repaired successfully: {repaired_file}")

            # Sovrascrivi il file originale con quello riparato
            shutil.move(repaired_file, pcap_file)
            print(f"Original PCAP file replaced with repaired version: {pcap_file}")

            # Riprova ad aprire il file riparato
            capture_pcap = pyshark.FileCapture(pcap_file)
        except subprocess.CalledProcessError as e:
            raise ValueError(f"Failed to repair pcap file: {e}")
        except Exception as e:
            raise ValueError(f"Unexpected error during pcap repair: {e}")

    test_result = {"test_result": "no"}  # inizializza la somma totale dei byte
    try:
        total_payload_length = 0
        for packet in capture_pcap:
            try:
                if packet.transport_layer is None:
                    continue
                payload = ""
                if packet.transport_layer == 'UDP' and hasattr(packet, 'udp'):
                    payload = packet.udp._all_fields.get("udp.payload", "").replace(":", "")
                elif packet.transport_layer == 'TCP' and hasattr(packet, 'tcp'):
                    payload = packet.tcp._all_fields.get("tcp.payload", "").replace(":", "")

                if not payload:
                    print("ERROR: Empty payload")
                    continue

                try:
                    payload = bytes.fromhex(payload).decode('ISO-8859-1')
                except ValueError as e:
                    print(f"Decoding error: {e}")
                    continue

                total_payload_length += len(payload)  # Somma correttamente i byte del payload

            except AttributeError as e:
                print(f"Packet processing error: {e}")
                continue
        if total_payload_length >0:
            test_result = {"test_result": "yes", "total_bytes": total_payload_length}            
        
    except Exception as e:
        print(f"Unexpected error during pcap analysis: {e}")

    return test_result


def exec(test_info):
    step_number = test_info.get("step_number")
    if step_number == 0:
        check_smartphone_connectivity(test_info)
    elif step_number == 1:
        start_capture(test_info)
    elif step_number == 2:
        stop_and_analyze(test_info)
    # ....


def check_smartphone_connectivity(test_info):
    """
    Ask user for connecting the smartphone to the same network
    """
    print("Step 0 of Local Connectivity: Started")

    try:    
        dbt = DBTests()
        dbt.connectDB(db_file)
        
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        dbt.update_test_info(instance_id=instance_id, status="running",start_time=str(datetime.datetime.now()))
        status = test_info["status"]
        
        next_step_number = step_number + 1
        next_status = "waiting"
        next_input_data = {}
        
        # get the device interface and ip address
        dev_id = test_info["device_id"]
        
        dbd = DBDevices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(device_id=dev_id)
        dbd.disconnectDB()
        
        device_interface = dev_info['interface']

        next_output_data = {"return_code": "success", "step_number": next_step_number, "step_results": {},
                            "output_for_user": {}}

        
        dbt.update_test_info(instance_id=instance_id, status=next_status, step_number=next_step_number,
                         input_data=next_input_data, output_data=next_output_data,start_time=str(datetime.datetime.now().replace(microsecond=0)))

        dbt.disconnectDB()
    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
        print("Generic error in Step 0 of Local Connectivity Test:")
        traceback.print_exc()
    print("Step 0 of Local Connectivity: Finished")
    return


def start_capture(test_info):
    """
    Starts the local connectivity test by setting firewall rules, running tshark, and capturing network traffic.
    """
    print("Step 1 of Local Connectivity: Started")
    try:
        # connect to the database
        dbt = DBTests()
        dbt.connectDB(db_file)
        
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        status = test_info["status"]

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status="running")


        next_step_number = step_number
        next_status = status
        next_input_data = {}
        next_output_data = {}
        dev_id = test_info["device_id"]
        test_type = test_info["test_type"]
        input_data = json.loads(test_info["input_data"])

        # get the device interface and ip address
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(device_id=dev_id)
        dbd.disconnectDB()

        device_interface = dev_info['interface']
        wan_interface = get_wan_interface_iproute()
        device_ip = dev_info['ip']
        device_mac = dev_info['mac']
        smartphone_mac = config["TESTS"]["DefaultSmartphoneMac"]
        pcap_name = f"{data_dir}/test_{test_type}_{dev_id}_{instance_id}.pcap"

        # Check if data_dir exists, if not create it
        if not os.path.exists(data_dir):
            os.makedirs(data_dir)
            print(f"Directory {data_dir} created.") 

        # Set firewall rules to block cloud connectivity and allow only local traffic

        set_firewall_rules(device_interface, wan_interface, device_mac, device_ip)

        # Start tshark capture
        tshark_filter = f"(ether src  {device_mac} and ether dst {smartphone_mac}) or (ether dst {device_mac} and ether src {smartphone_mac})"

        tshark_cmd = [
            "tshark",
            "-i", device_interface,
            "-f", tshark_filter,
            "-w", pcap_name
        ]
        #tshark_proc = subprocess.Popen(tshark_cmd)
        tshark_proc = subprocess.Popen(tshark_cmd, stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        tshark_pid = tshark_proc.pid
        
        next_status = "waiting"
        next_input_data = {
            "tshark_pid": tshark_pid,
            "pcap_name": pcap_name
        }
        next_step_number = next_step_number + 1
        next_output_data = {"return_code": "success", "step_number": next_step_number, "step_results": {},
                            "output_for_user": {}}

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status=next_status, step_number=next_step_number,
                             input_data=next_input_data, output_data=next_output_data)
        dbt.disconnectDB()
    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
        print("Generic error in Step 1 of Local Connectivity Test:")
        traceback.print_exc()
    print("Step 1 of Local Connectivity: Finished")
    return


def stop_and_analyze(test_info):
    """
            Stops the tshark process, removes firewall rules, and analyzes the captured pcap file.
    """
    print("Step 2 of Local Connectivity: Started")
    try:
        dbt = DBTests()
        dbt.connectDB(db_file)
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        status = test_info["status"]
        dbt.update_test_info(instance_id=instance_id, status="running")

        next_step_number = step_number
        next_status = status
        next_input_data = {}

        input_data = json.loads(test_info["input_data"])
        print(input_data)
        # get the device interface and ip address
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(device_id=dev_id)
        dbd.disconnectDB()

        device_interface = dev_info['interface']
        wan_interface = get_wan_interface_iproute()
        device_ip = dev_info['ip']
        device_mac = dev_info['mac']

        pcap_name = input_data["pcap_name"]
        tshark_pid = input_data["tshark_pid"]

        if is_tshark_process(tshark_pid):  # Assicurati che tshark_pid sia definito
            try:
                proc = psutil.Process(tshark_pid)
                if proc.is_running():
                    proc.terminate()  # Tenta di terminare il processo
                    try:
                        proc.wait(timeout=20)  # Aspetta che il processo termini
                    except psutil.TimeoutExpired:
                        print(f"Timeout: Process {tshark_pid} did not terminate in time.")
                        proc.kill()
                        proc.wait(timeout=5)
                else:
                    print(f"Process {tshark_pid} is not running.")
            except psutil.NoSuchProcess:
                print(f"Process {tshark_pid} does not exist anymore.")
            except Exception as e:
                print(f"Unexpected error while handling process {tshark_pid}: {e}")
        else:
            print(f"Process with PID {tshark_pid} is not 'tshark'.")

        try:
            os.waitpid(tshark_pid, 0)  # Rimuove il processo zombie
            print(f"Zombie process {tshark_pid} cleaned up.")
        except ChildProcessError:
            print(f"No zombie process to clean up for PID {tshark_pid}.")

        # Remove firewall rules
        ip_tables_cmd1 = f"sudo iptables -D FORWARD -i {device_interface} -o {wan_interface} -m mac --mac-source {device_mac} -j DROP"
        subprocess.run(ip_tables_cmd1, shell=True, check=True)
        ip_tables_cmd2 = f"sudo iptables -D FORWARD -i {wan_interface} -o {device_interface} -j DROP -d {device_ip}"
        subprocess.run(ip_tables_cmd2, shell=True, check=True)

        test_result = analyze_pcap(pcap_file=pcap_name)

        next_status = "complete"
        next_step_number = next_step_number + 1
        next_output_data = dict()
        next_output_data["res"]=test_result 

           #remove analyzed pcap
        if os.path.exists(pcap_name):
            try:
                os.remove(pcap_name)
                print(f"PCAP file {pcap_name} has been removed successfully.")
            except Exception as e:
                print(f"Failed to remove PCAP file {pcap_name}: {e}")
        else:
            print(f"PCAP file {pcap_name} does not exist, so cannot be removed.")

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status=next_status, step_number=next_step_number,
                             input_data=next_input_data, output_data=next_output_data, end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()


        
    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
        print("Generic error in Step 2 of Local Connectivity Test:")
        traceback.print_exc()
   

    print("Step 2 of Local Connectivity: Finished")
