import configparser
from DBDevices import DBDevices
from DBTests import DBTests
from Shell import Shell
import json
import subprocess

# this file contains the code for handling a sample tests

config_file = "/opt/mulini/config.ini"

config = configparser.ConfigParser()
config.read(config_file)

db_file = config["DB"]["DBFile"]

data_dir = config["DATA"]["DataDirectory"]

def exec(test_info):
    step_number = int(test_info.get("step_number"))
    if step_number == 0:
        # start the capture
        start_sample_test(test_info)
    elif step_number == 1:
        # stop the capture and save the file
        stop_sample_test(test_info)
    # ....

    

def start_sample_test(test_info):
    instance_id = test_info["instance_id"]
    dev_id = test_info["device_id"]
    test_type = test_info["test_type"]
    status = test_info["status"]
    step_number = test_info["step_number"]
    input_data = json.loads(test_info["input_data"])
    print(input_data)
    
    # get the device interface and ip address
    dbd = DBDevices()
    dbd.connectDB(db_file)
    dev_info = dbd.get_device_info(dev_id)
    dbd.disconnectDB()
    pcap_name = f"{data_dir}/test_{test_type}_{dev_id}_{instance_id}.pcap"
    # the start sample test simply starts a tshark capture
    # and saves the output to a file
    # start the capture
    shell = Shell()
    # start the tshark and return the pid
    #pid = shell.execute(f"sudo tshark -i {dev_info['interface']} -w {pcap_name} -f 'host {dev_info['ip']}' & echo $!")
    tshark_proc = subprocess.Popen(f"sudo tshark -i {dev_info['interface']} -w {pcap_name} -f 'host {dev_info['ip']}'", shell=True)
    
    pid = tshark_proc.pid
    print("HEEEEE")
    #store input_data for the next step
    next_input_data = {
        "tshark_pid": pid,
        "pcap_name": pcap_name
    }
    
    output_data = {"status":"success","result":0,"expected_user_input":[{"type":"btn","msg":"Stop","id":"stop_capture","value":"stop"}]}
    # update the test status in the database
    dbt = DBTests()
    dbt.connectDB(db_file)
    dbt.update_test_info(instance_id, status="waiting", step_number = step_number+1, input_data = next_input_data,output_data=output_data)
    dbt.disconnectDB()
    return

def stop_sample_test(test_info):
    
    instance_id = test_info["instance_id"]
    dev_id = test_info["device_id"]
    test_type = test_info["test_type"]
    status = test_info["status"]
    step_number = test_info["step_number"]
    input_data = json.loads(test_info["input_data"])
    user_data = input_data.get("user_data",{})
    
    pcap_name = input_data.get("pcap_name",None)
    pid = input_data.get("tshark_pid",None)
    
    # stop the tshark capture
    shell = Shell()
    # stop the tshark and return the pid
    shell.execute(f"sudo kill {pid}")
    #store input_data for the next step
    
    #analyze the pcap
    # for now we just count the number of packets in the file
    
    num_packets = Shell.execute(f"sudo tshark -r {pcap_name} | wc -l")
    #store the number of packets in the db
    num_packets = int(num_packets)
    output_data = {"status":"success","result":num_packets}
    
    # update the test status in the database
    dbt = DBTests()
    dbt.connectDB(db_file)
    dbt.update_test_status(instance_id, "complete", step_number = step_number, input_data = json.dumps({}),output_data=json.dumps(output_data))
    dbt.disconnectDB()
    return