import configparser
import traceback
import subprocess
import re
import json
import time
from DBDevices import DBDevices
from DBTests import DBTests
import datetime

import os
from scapy.all import rdpcap, TCP, UDP, IP


config_file = "/opt/mulini/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
try:
    basic_folder = config['GENERAL']['BasicFolder']
except KeyError:
    basic_folder = os.path.dirname(os.path.abspath(__file__))
    
db_file = basic_folder + "/" + config['DB']['DBFile']
data_dir = basic_folder + "/data"


# Compile regular expressions once
etc_re = re.compile(r"ETC: .*?\(([\d:]+) remaining\)")
port_re = re.compile(r"(\d+)/(\w+)\s+(open(?:\|filtered)?)")

def filter_pairs_by_port(list1, list2):
    """
    Returns the list of pairs from list1 such that the port does not appear in any pair in list2.

    Args:
    list1 (list of tuples): Each tuple is (protocol, port).
    list2 (list of tuples): Each tuple is (protocol, port).

    Returns:
    list of tuples: Filtered list from list1.
    """
    # Extract all ports from list2
    ports_in_list2 = {port for _, port in list2}
    
    # Filter list1 based on whether port is NOT in ports_in_list2
    filtered_list = [pair for pair in list1 if pair[1] not in ports_in_list2]

    return filtered_list





def find_used_ports(pcap_path, target_ip, proto_port_list):
    # Result: list of (protocol, port) actually used by the device
    found_combinations = []

    # Check if file exists
    if not os.path.isfile(pcap_path):
        print(f"Error: File '{pcap_path}' not found.")
        return found_combinations

    # Validate and clean protocol-port list
    valid_protocols = {'tcp', 'udp'}
    cleaned_proto_port_list = []
    for item in proto_port_list:
        if len(item) != 2:
            print(f"Warning: Skipping invalid entry (not a tuple of length 2): {item}")
            continue
        proto, port = item
        proto = proto.lower()
        if proto not in valid_protocols:
            print(f"Warning: Unsupported protocol '{proto}' in {item}")
            continue
        if not isinstance(port, int) or not (0 <= port <= 65535):
            print(f"Warning: Invalid port '{port}' in {item}")
            continue
        cleaned_proto_port_list.append((proto, port))

    if not cleaned_proto_port_list:
        print("No valid protocol-port pairs to analyze.")
        return found_combinations

    try:
        packets = rdpcap(pcap_path)
    except Exception as e:
        print(f"Error reading pcap file: {e}")
        return found_combinations

    for pkt in packets:
        if IP not in pkt:
            continue

        ip_layer = pkt[IP]
        src_ip = ip_layer.src
        dst_ip = ip_layer.dst

        # Check TCP
        if TCP in pkt:
            tcp_layer = pkt[TCP]
            for proto, port in cleaned_proto_port_list:
                if proto == 'tcp':
                    if src_ip == target_ip and tcp_layer.sport == port:
                        if (proto, port) not in found_combinations:
                            found_combinations.append((proto, port))
                    elif dst_ip == target_ip and tcp_layer.dport == port:
                        if (proto, port) not in found_combinations:
                            found_combinations.append((proto, port))

        # Check UDP
        elif UDP in pkt:
            udp_layer = pkt[UDP]
            for proto, port in cleaned_proto_port_list:
                if proto == 'udp':
                    if src_ip == target_ip and udp_layer.sport == port:
                        if (proto, port) not in found_combinations:
                            found_combinations.append((proto, port))
                    elif dst_ip == target_ip and udp_layer.dport == port:
                        if (proto, port) not in found_combinations:
                            found_combinations.append((proto, port))

    return found_combinations




def find_used_portsOLD(pcap_files):
    used_ports = set()

    # Check if the list of PCAP files is empty
    if not pcap_files:
        print("[INFO] No PCAP files provided.")
        return []

    print(f"[INFO] Found {len(pcap_files)} PCAP files to analyze.")

    # Iterate over each PCAP file
    for i, pcap_path in enumerate(pcap_files, 1):
        print(f"[{i}/{len(pcap_files)}] Analyzing {pcap_path}")

        # Build the tshark command to filter external SYN packets or UDP traffic
        command = [
            "tshark", "-r", pcap_path,
            "-Y", "!(ip.src >= 10.0.0.0 && ip.src <= 10.255.255.255) && "
                  "!(ip.src >= 172.16.0.0 && ip.src <= 172.31.255.255) && "
                  "!(ip.src >= 192.168.0.0 && ip.src <= 192.168.255.255) && "
                  "!(ip.dst >= 10.0.0.0 && ip.dst <= 10.255.255.255) && "
                  "!(ip.dst >= 172.16.0.0 && ip.dst <= 172.31.255.255) && "
                  "!(ip.dst >= 192.168.0.0 && ip.dst <= 192.168.255.255) && "
                  "((tcp.flags.syn == 1 && tcp.flags.ack == 0) || udp)",
            "-T", "fields",
            "-e", "tcp.dstport",
            "-e", "udp.dstport"
        ]

        try:
            # Run the command and capture the output
            result = subprocess.run(command, capture_output=True, text=True, check=True)
            lines = result.stdout.splitlines()

            # Extract destination ports from each line
            for line in lines:
                ports = line.split("\t")
                if len(ports) >= 1 and ports[0].isdigit():
                    used_ports.add(('tcp', int(ports[0])))
                if len(ports) >= 2 and ports[1].isdigit():
                    used_ports.add(('udp', int(ports[1])))

        except subprocess.CalledProcessError as e:
            print(f"[ERROR] tshark failed on {pcap_path}: {e}. No ports found.")

    # Return the list of ports as sorted tuples, sorted by port number
    return sorted(used_ports, key=lambda x: x[1])




#scan_type_re = re.compile(r"\[(\d+)\s*(UDP)?\s*ports\]")
def parse_remaining_time_and_protocol(line):
    """Extract remaining time and scan type (TCP/UDP) from a line."""
    remaining_seconds = None
    protocol = "TCP"  # Default to TCP unless stated otherwise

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
        remaining_seconds = h * 3600 + m * 60 + s

    #scan_match = scan_type_re.search(line)
    #if scan_match:
        #if scan_match.group(2):  # If "UDP" is captured
            #protocol = "UDP"
    print(line)
    if "UDP Scan Timing: About" in str(line):
        protocol = "UDP"
    if remaining_seconds is not None:
        return remaining_seconds, protocol

    return None, None




def parse_port_info(line):
    """Extract (port, protocol) if the port is open or open|filtered."""
    match = port_re.search(line)
    if match:
        port = int(match.group(1))
        protocol = match.group(2)
        return (str(protocol), str(port))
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
        dbt.update_test_info(instance_id=instance_id, status="running",start_time=str(datetime.datetime.now()))



        next_step_number = step_number + 1
        next_input_data = {}

        # get the device interface and ip address
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(device_id=dev_id)
        dbd.disconnectDB()

        device_interface = dev_info['interface']

        next_output_data = {"return_code": "success", "step_number": next_step_number, "step_results": {},
                            "output_for_user": {"tshark_time": 20}}


        dbt.update_test_info(instance_id=instance_id, status="pending", step_number=next_step_number,
                         input_data=next_input_data, output_data=next_output_data, start_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()

    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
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
        dbt.update_test_info(instance_id=instance_id, status="running")

        next_step_number = step_number
        next_input_data = {}
        next_output_data = {}
        dev_id = test_info["device_id"]
        test_type = test_info["test_type"]
        if test_info["input_data"] == "":
            input_data = {}
        else:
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
        #command = ["sudo", "nmap", "-p-", "-sS", "-sU", "--stats-every", "10s", device_ip]
        command = ["sudo", "nmap", "-sS", "--stats-every", "10s", device_ip]

        #command=["ls"]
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
            new_remaining, protocol = parse_remaining_time_and_protocol(line)
            if new_remaining is not None:
                remaining_seconds = new_remaining
                next_output_data["eta"]=remaining_seconds
                next_output_data["scan_type"]=protocol
                dbt.update_test_info(instance_id=instance_id, output_data=next_output_data)
                print(f"Remaining time (seconds): {remaining_seconds}")

            # Check for open or open|filtered ports
            port_info = parse_port_info(line)
            if port_info:
                open_ports.append(port_info)

        #for testing
        #open_ports.append(("tcp", 80))
        #open_ports.append(("tcp", 443))
        #open_ports.append(("udp", 53))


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
                         input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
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
        dbt.update_test_info(instance_id=instance_id, status="running")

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
        # Get the tshark time from user data
        # If not provided, use a default value (e.g., 20 seconds)
        # This should be set in the input_data when the test is created
        # or in the database 
        if "user_data" not in input_data:
            input_data["user_data"] = {}
        if "tshark_time" not in input_data["user_data"]:
             input_data["user_data"]["tshark_time"] = 20   

        tshark_time=input_data["user_data"]["tshark_time"]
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
        while time.time() - start_time < tshark_time +10:
            # Check if tshark has finished
            return_code = tshark_proc.poll()
            if return_code is not None:
                print("Tshark process has finished or was killed externally.")
                break
            time.sleep(10)  # Small sleep to avoid busy waiting, but still responsive

            # Print remaining time
            remaining_time = tshark_time - (time.time() - start_time)
            # approximate remaining time to seconds
            remaining_time = int(remaining_time)
            # If remaining time is negative, set it to 0
            if remaining_time < 0:
                remaining_time = 0
            
            # Update the database with remaining time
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
                         input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
        print("Generic error in Step 1 of Unused_Port Test:")
        traceback.print_exc()
    print("Step 2 of Unused_Ports: Finished")
  

def analyze_ports(test_info):
    """
           Find used ports on pcap and compare them with open ports
    """

    try:
        dbt = DBTests()
        dbt.connectDB(db_file)
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        status = test_info["status"]
        input_data = json.loads(test_info["input_data"])
        dbt.update_test_info(instance_id=instance_id, status="running")

        next_step_number = step_number
        next_input_data = {}
          
        print("Open ports:")
        open_ports_str=input_data["open_ports"]
        open_ports = [(str(protocol), int(port)) for protocol, port in open_ports_str]
        # Sort the list of open ports
        print(open_ports)
    

        pcap_file=input_data["pcap_file"]
        
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(device_id=dev_id)
        dbd.disconnectDB()
        device_ip = dev_info['ip'] 


        used_ports=find_used_ports(pcap_file,device_ip,open_ports)

        print("Used ports:")
        print(used_ports)

      
        
        filtered_ports=filter_pairs_by_port(open_ports,used_ports)
        
   
        test_result = {"test_result": "yes", "used_ports":used_ports, "open_ports":open_ports, "unused_ports": filtered_ports} 
        if(len(filtered_ports) > 0):
            test_result = {"test_result": "no", "used_ports":used_ports, "open_ports":open_ports, "unused_ports": filtered_ports} 
            print("Unused ports:")
            print(filtered_ports)
        
        next_output_data={}
        next_output_data["res"]=test_result

                # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status="complete", step_number=next_step_number,
                             input_data=next_input_data, output_data=next_output_data, end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
            

    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
        input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
        print("Generic error in Step 3 of Unused_Port Test:")
        traceback.print_exc()
    print("Step 3 of Unused_Ports: Finished")