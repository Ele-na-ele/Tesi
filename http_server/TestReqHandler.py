from DBTests import DBTests
from DBDevices import DBDevices
from DBRegulations import DBRegulations
import time
import json

config_file = "/opt/mulini/config.ini"

class TestReqHandler():
    def __init__(self,db_file,debug=True):
        self.db_file = db_file
        self.dbd = DBDevices(debug=debug)
        self.dbt = DBTests()
        self.dbr = DBRegulations()
        
    # handle exec request (on new tests)
    def handle_new_test_request(self,device_id,test_type,user_data=None):
        
        # First check that the device exists and is connected
        self.dbd.connectDB(self.db_file)
        device_info = self.dbd.get_device_info(device_id)
        self.dbd.disconnectDB()
        
        if device_info is None:
            return False, "Device for the test not found"
        
        if not device_info.get("connected",False):
            return False, "Device not connected"
        
    
        # Check that the test is available for the device
        self.dbt.connectDB(self.db_file)
        if not self.dbt.is_test_available(device_id, test_type):
            self.dbt.disconnectDB()
            return False, "Test not available for this device"
        
        # Then check in the db that the test is not already running (if completed maybe you want to run it again)
        test_info = self.dbt.get_test_info(device_id = device_id, test_type = test_type)
        if test_info is not None and test_info["status"] not in ["failed","complete"]:
            self.dbt.disconnectDB()
            return False, "Test already running"

        input_data = {}
        if user_data:
            input_data = {
                "user_data": user_data
            }
        # If the test is available and not already running, insert it into the instanced_tests table
        # At the moment the test is added with status 'running' and step_number 1
        self.dbt.insert_new_test(device_id, test_type, status='pending',input_data = json.dumps(input_data))
        self.dbt.disconnectDB()
        return True,"Test Scheduled"

    # handle an exec request (on existing tests)
    def handle_exec_request(self,instance_id=None,device_id=None,test_type=None,step_number=0,user_data={}):
       
        # check that test exists
        self.dbt.connectDB(self.db_file)
        test_info = self.dbt.get_test_info(instance_id=instance_id, device_id=device_id, test_type=test_type)
        if test_info is None:
            self.dbt.disconnectDB()
            return False, "Test not found"
        
        instance_id = test_info["instance_id"]
        device_id = test_info["device_id"]
        
        # check that the device exists
        self.dbd.connectDB(self.db_file)
        device_info = self.dbd.get_device_info(device_id)
        self.dbd.disconnectDB()
        if device_info is None:
            self.dbt.disconnectDB()
            return False, "Device for the test not found"

        # check that the device is connected
        if not device_info.get("connected",False):
            self.dbt.disconnectDB()
            return False, "Device not connected"
        
        
        # check that the test is on the correct step number
        if test_info["step_number"] != step_number:
            self.dbt.disconnectDB()
            return False, "Incorrect step number"

        # check that the test is in status waiting (otherwise what is the user asking?)
        if test_info["status"] != "waiting":
            self.dbt.disconnectDB()
            return False, "Test is not waiting for user inputs"
        
        # extend the input_data dict with a field for user_data
        input_data = json.loads(test_info.get("input_data",{}))
        input_data["user_data"] = input_data.get("user_data", {}) #check if there is user_data or set to empty dict
        input_data["user_data"].update(user_data)
        
        #check everything then set the req to pending with the new step number and input data
        self.dbt.update_test_info(instance_id, status="pending", step_number=step_number, input_data=json.dumps(input_data))
        self.dbt.disconnectDB()
        
        # if you want to customize the answer you could do it here
        return True,"Test Executed"
    
    def handle_get_instanced_tests(self, device_id):
        # First, check that device exists
        self.dbd.connectDB(self.db_file)
        dev_info = self.dbd.get_device_info(device_id)
        self.dbd.disconnectDB()
        
        if dev_info is None:
            return False, "Device not found"
        
        # Connect to the database and fetch instanced tests for the device
        self.dbt.connectDB(self.db_file)
        instanced_tests = self.dbt.get_instanced_tests(device_id)
        self.dbt.disconnectDB()
        
        return True, instanced_tests
        
    def handle_get_available_tests(self, device_id):
        # First, check that device exists
        self.dbd.connectDB(self.db_file)
        device_info = self.dbd.get_device_info(device_id)
        self.dbd.disconnectDB()
        
        if device_info is None:
            return False, "Device not found"
        
        # Connect to the database and fetch instanced tests for the device
        self.dbt.connectDB(self.db_file)
        instanced_tests = self.dbt.get_available_tests(device_id)
        self.dbt.disconnectDB()
        
        return True, instanced_tests

    # handle the manage_device request from the user: returns device info, list of active tests for device, list of available (not active) tests for device, list of completed tests
    def handle_manage_device_request(self,device_id):
        
        self.dbd.connectDB(self.db_file)
        dev_info = self.dbd.get_device_info(device_id)
        self.dbd.disconnectDB()
        
        if dev_info is None:
            return False, "Device not found"
        
        self.dbt.connectDB(self.db_file)
        
        # one active test per type
        active_tests = self.dbt.get_active_tests_limited(device_id)
        # all available tests for the device (not running or completed)
        available_tests = self.dbt.get_available_inactive_tests(device_id)
        # all completed (complete or failed) tests for the device (one per type)
        complete_tests = self.dbt.get_complete_tests_limited(device_id)
        self.dbt.disconnectDB()
        message = {
            "dev_info": dev_info,
            "active_tests": active_tests,
            "available_tests": available_tests,
            "complete_tests":complete_tests
        }
        return True, message

    # handle the manage_test request from the user: returns the active test (if any) and the list of past completed tests for that device for that specific test_type
    def handle_manage_test_request(self,device_id,test_type):
        self.dbd.connectDB(self.db_file)
        dev_info = self.dbd.get_device_info(device_id)
        self.dbd.disconnectDB()
        
        if dev_info is None:
            return False, "Device not found"
        
        
        self.dbt.connectDB(self.db_file)
        test_type_info = self.dbt.get_test_type_info(test_type)
        
        if test_type_info is None:
            self.dbt.disconnectDB()
            return False, "Test type not found"
        

        active_test = self.dbt.get_active_test_by_type(device_id, test_type)
        complete_tests = self.dbt.get_complete_tests_by_type(device_id, test_type)
        self.dbt.disconnectDB()

        message = {
            "active_test": active_test,
            "complete_tests":complete_tests
        }
        
        # questa è una prova
        return True, message

    # handle the periodical polling
    def handle_check_instance(self,instance_id):
        if instance_id is None:
            return False, "Instanced test not found"
        
        self.dbt.connectDB(self.db_file)
        active_test = self.dbt.get_test_info(instance_id=instance_id)
        self.dbt.disconnectDB()
        
        if active_test is None:
            return False, "Instanced test not found"
        
        active_test["output_data"] = json.loads(active_test.get("output_data","{}"))
        active_test["input_data"] = json.loads(active_test.get("input_data","{}"))

        message = {
            "active_test": active_test
        }
        return True, message
    
    # handle the delete instance request for the instance_id: remove the instanced test
    def handle_delete_instance(self, instance_id):
        if instance_id is None:
            return False, "Instanced test not found"
        
        self.dbt.connectDB(self.db_file)
        active_test = self.dbt.get_test_info(instance_id=instance_id)
        if active_test is None:
            self.dbt.disconnectDB()
            return False, "Instanced test not found"
        
        # delete the test
        self.dbt.delete_instanced_test(instance_id)
        self.dbt.disconnectDB()
        
        return True, "Test deleted"
    
    # handle the delete device request for the device: remove all the instanced tests
    def handle_delete_device(self, device_id):
        if device_id is None:
            return False, "Device not found"
        
        # First, check that device exists
        self.dbd.connectDB(self.db_file)
        device_info = self.dbd.get_device_info(device_id)
        if device_info is None:
            self.dbd.disconnectDB()
            return False, "Device not found"
        
        #  delete instances of the device
        self.dbt.connectDB(self.db_file)
        self.dbt.delete_instanced_tests_by_device(device_id)
        self.dbt.disconnectDB()

        # delete the device
        self.dbd.delete_device(device_id)
        self.dbd.disconnectDB()
        
        return True, "Device deleted"

    # start regulation check for a specific device
    def handle_start_regulation_device(self, regulation_id, device_id):
        if device_id is None:
            return False, "Device not found"
        
        if regulation_id is None:
            return False, "Regulation not found"
        
        self.dbd.connectDB(self.db_file)
        def_info = self.dbd.get_device_info(device_id)
        self.dbd.disconnectDB()
        if def_info is None:
            return False, "Device not found"
        
        self.dbr.connectDB(self.db_file)
        regulations_info = self.dbr.get_regulation_info(regulation_id)
        self.dbr.disconnectDB()
        
        for test in regulations_info["associated_tests"]:
            self.handle_new_test_request(device_id, test)
        
        return True, "Regulations started"
        
    
    # start a regulation check for all devices
    def handle_start_regulation(self,regulation_id,devices=None):
        
        
        self.dbr.connectDB(self.db_file)
        regulation_info = self.dbr.get_regulation_info(regulation_id)
        if regulation_info is None:
            return False, "Regulation not found"
        
        self.dbr.enable_regulation(regulation_id)
        
        
        if not devices:
            devices = self.dbr.get_compatible_devices_for_regulation(regulation_id)
        
        self.dbr.disconnectDB()
        
        for device in devices:
            device_id = device["dev_id"]
            # Start regulations for each device
            success, message = self.handle_start_regulation_device(regulation_id,device_id)
            #if not success:
            #    return False, message
        
        return True, "Regulations started for all devices"

    def check_regulation_status(self,regulation_id):
        return True, "Regulation status checked"
    
    def get_regulation_attributes(self,regulation):
        self.dbr.connectDB(self.db_file)
        compatible_devs = self.dbr.get_compatible_devices_for_regulation(regulation["regulation_id"])
        regulation["devices"] = compatible_devs
        for dev in compatible_devs:
            if regulation.get("enabled", 0) == 1:
                dev["status"] = self.dbr.get_regulation_status(regulation["regulation_id"], dev["dev_id"])
            else:
                dev["status"] = "disabled"
        self.dbr.disconnectDB()
        
        regulation["n_comp"] = len([dev for dev in compatible_devs if dev.get("status","") == "compliant"])
        regulation["n_non_comp"] = len([dev for dev in compatible_devs if dev.get("status","") == "non_compliant"])
        regulation["n_review"] = len([dev for dev in compatible_devs if dev.get("status","") in ["pending","failed","running"]])
    
        return regulation
    
    def handle_get_regulations(self):
        # Get all regulations
        try:
            self.dbr.connectDB(self.db_file)
            regulations = self.dbr.get_regulations_list()
            self.dbr.disconnectDB()
        except:
            return []
        if not regulations:
            return []
        
        for regulation in regulations:
            regulation = self.get_regulation_attributes(regulation)
            
        return regulations
    
    def handle_check_regulation(self, regulation_id):
        if regulation_id is None:
            return False, "Regulation not found"
        
        try:
            self.dbr.connectDB(self.db_file)
            regulation = self.dbr.get_regulation_info(regulation_id)
            self.dbr.disconnectDB()
        except:
            return False, "Error connecting to the database"
        
        if regulation is None:
            return False, "Regulation not found"
        
        # Get the status of the regulation
        regulation = self.get_regulation_attributes(regulation)
        
        message = {
            "regulation": regulation
        }
        
        return True, message
    
    
    
    
    def handle_download_device_report(self,device_id):
        self.dbd.connectDB(self.db_file)
        dev_info = self.dbd.get_device_info(device_id)
        self.dbd.disconnectDB()
        
        if dev_info is None:
            return False, "Device not found"
        
        self.dbt.connectDB(self.db_file)
        
        # all completed (complete or failed) tests for the device (one per type)
        complete_tests = self.dbt.get_complete_tests_limited(device_id)
        self.dbt.disconnectDB()
        message = {
            "dev_info": dev_info,
            "complete_tests":complete_tests
        }
        return True, message