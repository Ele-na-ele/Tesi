import configparser
import signal
import traceback
import subprocess
import re
import json
import time
from DBDevices import DBDevices
from DBTests import DBTests
import datetime
import os
import sys

config_file = "/opt/mulini/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
try:
    basic_folder = config['GENERAL']['BasicFolder']
except KeyError:
    basic_folder = os.path.dirname(os.path.abspath(__file__))
    
db_file = basic_folder + "/" + config['DB']['DBFile']
data_dir = basic_folder + "/data"
auxiliary_dir = basic_folder + "/mulini_tests/auxiliary"



def analyzeLog(log_path: str) -> bool:
    with open(log_path, 'r', encoding='utf-8') as file:
        for line in file:
            # Search for specific patterns in the log file
            if 'HTTP/1.1' in line or '-> tcp ->' in line or '<- tcp <-' in line:
                return True
    return False



def exec(test_info):
    step_number = test_info.get("step_number")
    if step_number == 0:
        startTCPReset(test_info)
    elif step_number == 1:
        startMITMProxy(test_info)
    elif step_number == 2:
        analyzeMITMResult(test_info)



def startTCPReset(test_info):
    """
    Start the TCP reset attack to disconnect active TLS Connection
    """
    print("Step 0 of TLS_Intercept Test: Started")
   
    try:    
       
        dbt = DBTests()
        dbt.connectDB(db_file)
        
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
    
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
        device_mac= dev_info['mac']
        reset_time = 100


        next_output_data = {}
        command=f"sudo {sys.executable} {auxiliary_dir}/TCPreset.py {device_mac} {device_interface} {reset_time}"
        subprocess.run(command, shell=True, check=True)
        command=f"sudo iptables -t nat -I PREROUTING 1 -m mac --mac-source {device_mac} -i {device_interface} -p tcp -m tcp -j REDIRECT --to-ports 8080"
        subprocess.run(command, shell=True, check=True)
    
        dbt.update_test_info(instance_id=instance_id, status="pending", step_number=next_step_number,
                         input_data=next_input_data, output_data=next_output_data, start_time=str(datetime.datetime.now()))
        dbt.disconnectDB()

    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now()))
        dbt.disconnectDB()
        print("Generic error in Step 0 of TLS_Intercept Test:")
        traceback.print_exc()
    print("Step 0 of TLS_Intercept Test: Finished")
  
def startMITMProxy(test_info):
    """
    Start the MITM Proxy to intercept TLS traffic
    """
    print("Step 1 of TLS_Intercept Test: Started")

    try:
        dbt = DBTests()
        dbt.connectDB(db_file)

        instance_id = test_info["instance_id"]
        dev_id = test_info["device_id"]
        test_type = test_info["test_type"]
        
        step_number = test_info["step_number"]

        dbt.update_test_info(instance_id=instance_id, status="running")


        next_step_number = step_number+1
        dev_id = test_info["device_id"]
        test_type = test_info["test_type"]

        #log file mitmdump
        log_mitmdump = f"{data_dir}/log_test_{test_type}_{dev_id}_{instance_id}.txt"
        mitdump_path=  f"{auxiliary_dir}/mitmdump"

        process = subprocess.Popen(
            [
                "bash",
                mitdump_path,
                "--mode", "transparent",
                "--tcp-hosts=.*",
                "--flow-detail=4",
                "--ssl-insecure"
            ],
            stdout=open(log_mitmdump, "w"),
            stderr=subprocess.STDOUT,
            preexec_fn=os.setsid  
        )

        DURATION = 60  
        try:
            time.sleep(DURATION)
        finally:
            os.killpg(os.getpgid(process.pid), signal.SIGTERM)

        dbt.update_test_info(instance_id=instance_id, status="pending", step_number=next_step_number,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now()))

    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now()))
        dbt.disconnectDB()
        print("Generic error in Step 1 of TLS_Intercept Test:")
        traceback.print_exc()
    print("Step 1 of TLS_Intercept Test: Finished")



def analyzeMITMResult(test_info):
    """
    Analyze the results of the MITM Proxy
    """
    print("Step 2 of TLS_Intercept Test: Started")

    try:
        dbt = DBTests()
        dbt.connectDB(db_file)

        instance_id = test_info["instance_id"]
        dev_id = test_info["device_id"]
        test_type = test_info["test_type"]
        
        step_number = test_info["step_number"]

        dbt.update_test_info(instance_id=instance_id, status="running")


        next_step_number = step_number
        dev_id = test_info["device_id"]
        test_type = test_info["test_type"]

        #log file mitmdump
        log_mitmdump = f"{data_dir}/log_test_{test_type}_{dev_id}_{instance_id}.txt"



        test_result = {"test_result": "yes"} 
        if(analyzeLog(log_mitmdump)): 
            test_result = {"test_result": "no"}  
        next_output_data={}
        next_output_data["res"]=test_result

        

        dbt.update_test_info(instance_id=instance_id, status="complete", step_number=next_step_number,
                         input_data={}, output_data=next_output_data,end_time=str(datetime.datetime.now()))

    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now()))
        dbt.disconnectDB()
        print("Generic error in Step 2 of TLS_Intercept Test:")
        traceback.print_exc()
    print("Step 2 of TLS_Intercept Test: Finished")

