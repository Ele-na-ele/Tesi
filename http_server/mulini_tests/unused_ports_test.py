import configparser
import traceback
import subprocess
import re
import json
import time
from DBDevices import DBDevices
from DBTests import DBTests

config_file = "/opt/mulini/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
db_file = config["DB"]["DBFile"]
data_dir = config["DATA"]["DataDirectory"]


# Compile regular expressions once
etc_re = re.compile(r"ETC: .*?\(([\d:]+) remaining\)")
port_re = re.compile(r"(\d+)/(\w+)\s+(open(?:\|filtered)?)")
   


def parse_remaining_time(line):
    """Extract remaining time from a line and return it in seconds."""
    match = etc_re.search(line)
    if match:
        time_str = match.group(1)  # e.g., "0:01:22"
        parts = list(map(int, time_str.split(":")))
        if len(parts) == 3:
            h, m, s = parts
        elif len(parts) == 2:
            h, m, s = 0, *parts
        else:
            h, m, s = 0, 0, parts[0]
        return h * 3600 + m * 60 + s
    return None

def parse_port_info(line):
    """Extract (port, protocol) if the port is open or open|filtered."""
    match = port_re.search(line)
    if match:
        port = int(match.group(1))
        protocol = match.group(2)
        return (port, protocol)
    return None

def exec(test_info):
    step_number = test_info.get("step_number")
    if step_number == 0:
        get_test_parameters(test_info)
    elif step_number == 1:
        port_scanning(test_info)
    elif step_number == 2:
        traffic_capture(test_info)
    elif step_number == 3:
        analyze_ports(test_info)
    # ....


def get_test_parameters(test_info):
    """
    Ask user for timing of traffic analysis
    """
    print("Step 0 of Unused_Port Test: Started")
    try:    
        dbt = DBTests()
        dbt.connectDB(db_file)

        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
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
                         input_data=next_input_data, output_data=next_output_data)
        dbt.disconnectDB()

    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data="", output_data="")
        dbt.disconnectDB()
        print("Generic error in Step 0 of Unused_Ports Test:")
        traceback.print_exc()
    print("Step 0 of Unused_Ports Test: Finished")
    return


def port_scanning(test_info):
    """
    Receives user input and starts port scanning
    """
    print("Step 1 of Unused_Ports: Started")
    try:
        dbt = DBTests()
        dbt.connectDB(db_file)
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        status = test_info["status"]

        next_step_number = step_number
        next_input_data = {}
        next_output_data = {}
        dev_id = test_info["device_id"]
        test_type = test_info["test_type"]
        input_data = json.loads(test_info["input_data"])
        next_input_data=input_data

        # get the device interface and ip address
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(device_id=dev_id)
        dbd.disconnectDB()

        device_ip = dev_info['ip']

        # Nmap command: scan all TCP and UDP ports with progress stats every 10 seconds
        command = ["sudo", "nmap", "-p-", "-sS", "-sU", "--stats-every", "10s", device_ip]

        # Start the subprocess
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

        # Variables to hold remaining time and open ports
        remaining_seconds = None
        open_ports = []

        # Read the output line by line
        for line in process.stdout:
            line = line.strip()
            print(line)

            # Check for remaining time
            new_remaining = parse_remaining_time(line)
            if new_remaining is not None:
                remaining_seconds = new_remaining
                next_output_data["eta"]=remaining_seconds
                dbt.update_test_info(instance_id=instance_id, output_data=next_output_data)
                print(f"Remaining time (seconds): {remaining_seconds}")

            # Check for open or open|filtered ports
            port_info = parse_port_info(line)
            if port_info:
                open_ports.append(port_info)


        next_input_data["open_ports"]=open_ports  
        next_step_number = next_step_number + 1
        next_output_data = {"return_code": "success", "step_number": next_step_number, "step_results": {},
                            "output_for_user": {}}

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status="pending", step_number=next_step_number,
                             input_data=next_input_data, output_data=next_output_data)
        dbt.disconnectDB()
    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data="", output_data="")
        dbt.disconnectDB()
        print("Generic error in Step 1 of Unused_Port Test:")
        traceback.print_exc()
    print("Step 1 of Unused_Ports: Finished")
    return


def traffic_capture(test_info):
    
    """
           Capture traffic for a given time
    """
    print("Step 2 of Unused_Ports: Started")
    try:
        dbt = DBTests()
        dbt.connectDB(db_file)
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        status = test_info["status"]

        next_step_number = step_number
        next_input_data = {}
        next_output_data = {}
        dev_id = test_info["device_id"]
        test_type = test_info["test_type"]
        input_data = json.loads(test_info["input_data"])
        next_input_data=input_data

        # get the device interface and ip address
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(device_id=dev_id)
        dbd.disconnectDB()

        device_ip = dev_info['ip'] 
        open_ports=input_data["open_ports"]
        tshark_time=input_data["user_data"]["user_data"]["tshark_time"]
        device_interface = dev_info['interface']
        pcap_name = f"{data_dir}/test_{test_type}_{dev_id}_{instance_id}.pcap"

       
        
        # Tshark filter
        tshark_filter = f"ip host {device_ip}"

        # Tshark command
        tshark_cmd = [
        "tshark",
        "-i", device_interface,
        "-f", tshark_filter,
        "-w", pcap_name,
        "-a", f"duration:{tshark_time}"  # Stop capture after 'tshark_time' seconds
]

        # Start tshark process
        tshark_proc = subprocess.Popen(tshark_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

        # Track when tshark process finishes or when time limit is reached
        start_time = time.time()
        
        # Run countdown and monitor tshark process simultaneously
        while time.time() - start_time < tshark_time:
            # Check if tshark has finished
            return_code = tshark_proc.poll()
            if return_code is not None:
                print("Tshark process has finished or was killed externally.")
                break
            time.sleep(10)  # Small sleep to avoid busy waiting, but still responsive

            # Print remaining time
            remaining_time = tshark_time - (time.time() - start_time)
            next_output_data["eta"]=remaining_time
            dbt.update_test_info(instance_id=instance_id, output_data=next_output_data)
            print(f"Remaining capture time: {int(remaining_time)} seconds")
        
        # If tshark hasn't finished yet, kill it after time limit
        if tshark_proc.poll() is None:
            print("Time limit reached. Killing tshark...")
            tshark_proc.terminate()
            tshark_proc.wait()  # Ensure tshark has terminated properly

        print("Capture completed.")
        next_input_data["open_ports"]=open_ports  
        next_input_data["pcap_file"]=pcap_name
        next_step_number = next_step_number + 1
        next_output_data = {"return_code": "success", "step_number": next_step_number, "step_results": {},
                            "output_for_user": {}}

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status="pending", step_number=next_step_number,
                             input_data=next_input_data, output_data=next_output_data)
        dbt.disconnectDB()
        
        
   
    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data="", output_data="")
        dbt.disconnectDB()
        print("Generic error in Step 1 of Unused_Port Test:")
        traceback.print_exc()
    print("Step 2 of Unused_Ports: Finished")
    return

def analyze_ports(test_info):
    """
           TODO
    """
    print("ANALYZE:TODO")
    input_data = json.loads(test_info["input_data"])
    print(input_data)
    return