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

etc_re = re.compile(r"ETC: .*?\(([\d:]+) remaining\)")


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



def port_scanning(test_info):
    """
    Receives user input and starts port scanning
    """
    services = {"telnet": [], "ssh": [], "ftp": []}
    services_compliance = {"telnet": {"compliance": "yes", "credentials":[]}, "ssh": {"compliance": "yes", "credentials":[]}, "ftp": {"compliance": "yes", "credentials":[]}} #DEFAULT: COMPLIANCE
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
        #device_ip = "127.0.0.1" #per prova

        # Nmap command: scan all TCP ports with progress stats every 10 seconds
        command = ["sudo", "nmap", "-sS", "-p-", "-sV", "--stats-every", "10s", device_ip] #-p- #"-p 0-1000"
        print(command)

        #command=["ls"]
        # Start the subprocess
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

        # Variables to hold remaining time and open ports
        remaining_seconds = None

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
            match = re.search(r"(\d+)/tcp\s+open\s+(\S+)", line)
            if match:
                port = int(match.group(1))
                service = match.group(2).lower()

                # Confronta il service con la lista di quelli che ti interessano
                for key in services:
                    if key in service:
                        services[key].append(port)

        #for testing
        #open_ports.append(("tcp", 80))
        #open_ports.append(("tcp", 443))
        #open_ports.append(("udp", 53))


        next_input_data["services"]=services 
        next_input_data["services_compliance"]=services_compliance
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
        print("Generic error in Step 0 of Dictionary_Attack Test:")
        traceback.print_exc()
    return


def parse_attempt_from_hydra_line(line):
    """
    Rileva un tentativo da hydra usando output verbose.
    Es: "[ATTEMPT] target 192.168.1.100 - login: admin - password: 1234"
    """
    if "[ATTEMPT]" in line:
        return 1  # ogni riga attempt vale un tentativo
    return 0


def parse_credentials_from_hydra_line(line):
    match = re.search(r'login:\s*(\S+)\s+password:\s*(\S+)', line)
    if match:
        return match.group(1), match.group(2)
    return None, None


def credential_bruteforce(test_info,service_name):
    """
    Receives user input and starts port scanning
    """
    try:
        dbt = DBTests()
        dbt.connectDB(db_file)
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        #status = test_info["status"]

        next_step_number = step_number
        next_input_data = {}
        next_output_data = {}
        dev_id = test_info["device_id"]
        #test_type = test_info["test_type"]
        if test_info["input_data"] == "":
            input_data = {}
        else:
            input_data = json.loads(test_info["input_data"])
        next_input_data=input_data
        services=next_input_data["services"]
        services_compliance=next_input_data["services_compliance"]
        port_list = services[service_name]

        # get the device interface and ip address
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(device_id=dev_id)
        dbd.disconnectDB()

        device_ip = dev_info['ip']
        #device_ip = "127.0.0.1" #per prova
        
        userlist="http_server/mulini_tests/username_list.txt" #TODO
        passlist="http_server/mulini_tests/password_list.txt" #TODO
        comboList="http_server/mulini_tests/combo.txt"
        print(os.getcwd())

        for port in port_list:
            print(f"[+] Running hydra on {service_name} ({device_ip}:{port})")

            '''
            command = [
                "hydra", "-L", userlist, "-P", passlist,
                "-s", str(port), "-V", device_ip, service_name,
                "-f"
            ]
            '''

            command = [
                "hydra", "-C", comboList,
                "-s", str(port), "-V", device_ip, service_name,
                "-f"
            ]

            try:
                process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

                total_attempts = 0
                found_username = ""
                found_password = ""
                credentials_found = False

                for line in process.stdout:
                    line = line.strip()
                    print(line)

                    # Conta tentativi
                    total_attempts += parse_attempt_from_hydra_line(line)

                    # Aggiorna il DB in tempo reale con tentativi
                    next_output_data["attempts_done"] = total_attempts
                    dbt.update_test_info(instance_id=instance_id, output_data=next_output_data)

                    # Check credenziali trovate
                    username, password = parse_credentials_from_hydra_line(line)
                    if username and password:
                        found_username = username
                        found_password = password
                        credentials_found = True
                        break  # "-f" ferma Hydra al primo successo

                process.wait()

                # Aggiorna compliance se trovato
                if credentials_found:
                    services_compliance[service_name]["compliance"] = "no"
                    services_compliance[service_name]["credentials"].append({
                        "port": port,
                        "username": found_username,
                        "password": found_password
                    })

            except Exception as e:
                print("[!] Error during the execution of Hydra:")
                traceback.print_exc()

        print(f"Step {next_step_number} ... con {services_compliance}")
        next_input_data["services"]=services 
        next_input_data["services_compliance"]=services_compliance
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
        print("Generic error in Step 1 of Dictionary_Attack Test:")
        traceback.print_exc()
    return



def check_compliance(test_info):
    """
    ???
    """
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
        if test_info["input_data"] == "":
            input_data = {}
        else:
            input_data = json.loads(test_info["input_data"])
        next_input_data=input_data
        services=next_input_data["services"]
        services_compliance=next_input_data["services_compliance"]

        is_compliant = True
        for service, info in services_compliance.items():
            ports = services.get(service, [])
            if ports and info["compliance"] == "no":
                is_compliant = False
                break

        test_result = {
            "test_result": "yes" if is_compliant else "no",
            "services_compliance": services_compliance
        }
        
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
        print("Generic error in Step 4 of Dictionary attack Test:")
        traceback.print_exc()


def exec(test_info):
    step_number = test_info.get("step_number")
    if step_number == 0:
        print("Step 0 of Dictionary_attack: Started")
        port_scanning(test_info) 
        print("Step 0 of Dictionary_attack: Finished")
    elif step_number == 1:
        print("Step 1 of Dictionary_attack: Started")
        credential_bruteforce(test_info,"telnet")
        print("Step 1 of Dictionary_attack: Finished")
    elif step_number == 2:
        print("Step 2 of Dictionary_attack: Started")
        credential_bruteforce(test_info,"ssh")
        print("Step 2 of Dictionary_attack: Finished")
    elif step_number == 3:
        print("Step 3 of Dictionary_attack: Started")
        credential_bruteforce(test_info,"ftp")
        print("Step 3 of Dictionary_attack: Finished")
    elif step_number == 4:
        print("Step 4 of Dictionary_attack: Started")
        check_compliance(test_info)
        print("Step 4 of Dictionary_attack: Finished")


#TODO:
'''
-manca il check della compliance
-manca la gestione delle eccezioni (con raise... in modo che il test risulti failed)
-manca la stima del tempo in hydra  [FATTO]
'''