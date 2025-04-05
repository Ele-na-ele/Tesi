from DBTests import DBTests
import configparser
import multiprocessing as mp
import time
import sample_test
from DBDevices import Devices

config_file = "/home/fabio/Desktop/mulini/mulini-app/config.ini"
config = configparser.ConfigParser()
config.read("/home/fabio/Desktop/mulini/mulini-app/config.ini")
db_file = config["DB"]["DBFile"]

class TestReqHandler():
    def __init__(self):
        self.db_file = db_file
        self.dbd = Devices()
        self.dbt = DBTests()
        
    # handle exec request (on new tests)
    def handle_new_test_request(self,device_id,test_type):
        
        # First, check that device exists
        self.dbd.connectDB(self.db_file)
        device_info = self.dbt.get_device_info(device_id)
        self.dbd.disconnectDB()
        if device_info is None:
            return False, "Device not found"
        
        # Connect to the database
        self.dbt.connectDB(self.db_file)
        
        # First of all, check that the test is available for the device
        if not self.dbt.is_test_available(device_id, test_type):
            self.dbt.disconnectDB()
            return False, "Test not available for this device"
        
        # Then check in the db that the test is not already running (if completed maybe you want to run it again)
        test_info = self.dbt.get_test_status(device_id, test_type)
        if test_info is not None and test_info["status"] != "completed":
            return False, "Test already running"

        # If the test is available and not already running, insert it into the instanced_tests table
        # At the moment the test is added with status 'running' and step_number 1
        self.dbt.insert_new_test(device_id, test_type, status='pending')    
        
        return True,"Test Scheduled"

    # handle an exec request (on existing tests)
    def handle_exec_request(self,test_id,step_number=0,input_data={}):
        self.dbt.connectDB(self.db_file)
        
        # check that test exists
        test_info = self.dbt.get_test_info(test_id)
        if test_info is None:
            self.dbt.disconnectDB()
            return False, "Test not found"
        
        # check that the test is on the correct step number
        if test_info["step_number"] != step_number:
            self.dbt.disconnectDB()
            return False, "Incorrect step number"

        # check that the test is in status waiting (otherwise what is the user asking?)
        if test_info["status"] != "waiting":
            self.dbt.disconnectDB()
            return False, "Test not in the corrrect status"
        
        # extend the input_data dict with the new input data
        input_data.update(test_info.get("input_data",{}))
        
        #check everything then set the req to pending with the new step number and input data
        self.dbt.update_test_info(test_id, status="pending", step_number=step_number, input_data=input_data)
        self.dbt.disconnectDB()
        
        # if you want to customize the answer you could do it here
        return True,"Test Executed"
    
    def handle_get_instanced_tests(self, device_id):
        # Connect to the database and fetch instanced tests for the device
        self.dbt.connectDB(self.db_file)
        instanced_tests = self.dbt.get_instanced_tests(device_id)
        self.dbt.disconnectDB()
        
        if not instanced_tests:
            return False, "No instanced tests found"
        
        return True, instanced_tests
