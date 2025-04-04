from DBTests import DBTests
import configparser
from DBDevices import Devices
from Shell import Shell
from subprocess import Popen, PIPE

def shell_exec(commands):
    p = Popen(commands, stdout=PIPE)
    return str(p.communicate()[0], 'utf-8')

# this file contains the code for handling a sample tests

config_file = "/home/fabio/Desktop/mulini/mulini-app/config.ini"

config = configparser.ConfigParser()
config.read(config_file)

db_file = config["DB"]["DBFile"]

data_dir = config["Data"]["DataDirectory"]

def start_sample_test(test_info):
    
    instance_id = test_info["instance_id"]
    dev_id = test_info["device_id"]
    test_type = test_info["test_type"]
    status = test_info["status"]
    step_number = test_info["step_number"]
    input_data = test_info["input_data"]
    
    # get the device interface and ip address
    dbd = Devices()
    dbd.connectDB(db_file)
    dev_info = dbd.get_device_info(dbd, dev_id)
    dbd.disconnectDB()
    
    pcap_name = f"{data_dir}/test_{test_type}_{dev_id}_{instance_id}.pcap"
    # the start sample test simply starts a tshark capture
    # and saves the output to a file
    # start the capture
    shell = Shell()
    # start the tshark and return the pid
    
    pid = shell_exec(f"sudo tshark -i {dev_info['interface']} -w {pcap_name} -f 'host {dev_info['ip']}' & echo $!")
    
    next_input_data = {
        "pid": pid,
        "pcap_name": pcap_name
    }
    
    input_data.update(next_input_data)
    
    # update the test status in the database
    dbt = DBTests()
    dbt.connectDB(db_file)
    dbt.update_test_status(instance_id, "waiting", step_number = step_number+1, input_data = input_data)
    dbt.disconnectDB()
    