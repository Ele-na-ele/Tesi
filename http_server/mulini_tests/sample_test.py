import configparser
import random
import traceback
import time
from DBDevices import DBDevices
from DBTests import DBTests
import datetime


config_file = "/opt/mulini/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
try:
    basic_folder = config['GENERAL']['BasicFolder']
except KeyError:
    basic_folder = os.path.dirname(os.path.abspath(__file__))
    
db_file = basic_folder + "/" + config['DB']['DBFile']
data_dir = basic_folder + "/data"


def exec(test_info):
    step_number = test_info.get("step_number")
    if step_number == 0:
        step0(test_info)
    elif step_number == 1:
        step1(test_info)
    elif step_number == 2:
        step2(test_info)



def step0(test_info):
    
    """
        Sample Test Step 0
    """
    print("Step 0 of Sample_Test: Started")
    try:
        dbt = DBTests()
        dbt.connectDB(db_file)
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        status = test_info["status"]

        dbt.update_test_info(instance_id=instance_id, status="running",start_time=str(datetime.datetime.now()))


        next_step_number = step_number+1
        next_input_data = {}
        next_output_data = {}
        dev_id = test_info["device_id"]    
        next_input_data={}

        time.sleep(10)  # Simulate some processing time

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status="pending", step_number=next_step_number,
                             input_data=next_input_data, output_data=next_output_data)
        dbt.disconnectDB()
            
    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
        print("Generic error in Step 2 of Sample_Test:")
        traceback.print_exc()
    print("Step 0 of SampleTest: Finished")


def step1(test_info):
    
    """
        Sample Test Step 0
    """
    print("Step 1 of Sample_Test: Started")
    try:
        dbt = DBTests()
        dbt.connectDB(db_file)
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        status = test_info["status"]
        dbt.update_test_info(instance_id=instance_id, status="running")

        next_step_number = step_number+1
        next_input_data = {}
        next_output_data = {}
        dev_id = test_info["device_id"]    
        next_input_data={}

        time.sleep(5)  # Simulate some processing time

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status="pending", step_number=next_step_number,
                             input_data=next_input_data, output_data=next_output_data)
        dbt.disconnectDB()
            
    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
        print("Generic error in Step 2 of Sample_Test:")
        traceback.print_exc()
    print("Step 1 of SampleTest: Finished")

def step2(test_info):
    
    """
        Sample Test Step 2
    """
    print("Step 2 of Sample_Test: Started")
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
        next_input_data={}

        time.sleep(10)  # Simulate some processing time
        if random.random() < 0.75: # Simulate a 75% chance of success
            next_output_data = {"return_code": "success", "step_number": next_step_number, "step_results": {},
                            "res": {"test_result": "yes"}}
        else:
            next_output_data = {"return_code": "success", "step_number": next_step_number, "step_results": {},
                            "res": {"test_result": "no"}}

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status="complete", step_number=next_step_number,
                             input_data=next_input_data, output_data=next_output_data,end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
            
    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
        print("Generic error in Step 2 of Sample_Test:")
        traceback.print_exc()
    print("Step 2 of SampleTest: Finished")
  