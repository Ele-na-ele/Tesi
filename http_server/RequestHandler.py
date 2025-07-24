from DBTests import DBTests
from DBDevices import DBDevices
from DBRegulations import DBRegulations
import time
import json
import os


class RequestHandler():
    def __init__(self,db_file,debug=True):
        self.db_file = db_file
        self.dbd = DBDevices(debug=debug)
        self.dbt = DBTests()
        self.dbr = DBRegulations()
        
    def handle_get_device_list(self):
        try:
            self.dbd.connectDB(self.db_file)
            devices = self.dbd.get_device_list()
            self.dbd.disconnectDB()
            return True, devices
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, []
        
        
    # handle exec request (on new tests)
    def handle_new_test_request(self,device_id,test_type,user_data=None):
        try:
            # First check that the device exists and is connected
            self.dbd.connectDB(self.db_file)
            device_info = self.dbd.get_device_info(device_id)
            self.dbd.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, "Error connecting to the database", 500
        
        if device_info is None:
            return False, "Device for the test not found", 400
        
        if not device_info.get("connected",False):
            return False, "Device not connected", 400
        
        # Check that the test is available for the device
        try:
            self.dbt.connectDB(self.db_file)
            if not self.dbt.is_test_available(device_id, test_type):
                self.dbt.disconnectDB()
                return False, "Test not available for this device", 400
        
            # Then check in the db that the test is not already running (if completed maybe you want to run it again)
            test_info = self.dbt.get_test_info(device_id = device_id, test_type = test_type)
            if test_info is not None and test_info["status"] not in ["failed","complete"]:
                self.dbt.disconnectDB()
                return False, "Test already running", 400
    
            input_data = {}
            if user_data:
                input_data = {
                    "user_data": user_data
                }
            new_test = {
                "device_id": device_id,
                "test_type": test_type,
                "status": "pending",
                "input_data": json.dumps(input_data)
            }
            self.dbt.insert_new_instanced_test(new_test)
            self.dbt.disconnectDB()
            
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbt.disconnectDB()
            return False, "Error connecting to the database", 500
        
        return True,"Test Scheduled", 200

    # handle an exec request (on existing tests)
    def handle_exec_request(self,instance_id=None,device_id=None,test_type=None,step_number=0,user_data={}):
       
        # check that test exists
        try:
            self.dbt.connectDB(self.db_file)
            test_info = self.dbt.get_test_info(instance_id=instance_id, device_id=device_id, test_type=test_type)
            self.dbt.disconnectDB()
            if test_info is None:
                return False, "Test not found", 400
        except:
            print("Error connecting to the database")
            self.dbt.disconnectDB()
            return False, "Error connecting to the database", 500
    
        instance_id = test_info["instance_id"]
        device_id = test_info["device_id"]
        
        # check that the device exists
        try:
            self.dbd.connectDB(self.db_file)
            device_info = self.dbd.get_device_info(device_id)
            self.dbd.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, "Error connecting to the database", 500
        
        if device_info is None:
            return False, "Device for the test not found", 400

        # check that the device is connected
        if not device_info.get("connected",False):
            return False, "Device not connected", 400
        
        
        # check that the test is on the correct step number
        if test_info["step_number"] != step_number:
            return False, "Incorrect step number", 400

        # check that the test is in status waiting (otherwise what is the user asking?)
        if test_info["status"] != "waiting":
            return False, "Test is not waiting for user inputs", 400
        
        # extend the input_data dict with a field for user_data
        input_data = json.loads(test_info.get("input_data",{}))
        input_data["user_data"] = input_data.get("user_data", {}) #check if there is user_data or set to empty dict
        input_data["user_data"].update(user_data)
        
        #check everything then set the req to pending with the new step number and input data
        try:
            self.dbt.connectDB(self.db_file)
            print("OK")
            self.dbt.update_test_info(instance_id, status="pending", step_number=step_number, input_data=json.dumps(input_data))
            self.dbt.disconnectDB()
        except Exception as e:
            print(f"Error updating test info: {e}")
            self.dbt.disconnectDB()
            return False, "Error updating test info", 500
        
        # if you want to customize the answer you could do it here
        return True,"Test Executed", 200
    
    def handle_get_instanced_tests(self, device_id):
        
        # First, check that device exists
        try:
            self.dbd.connectDB(self.db_file)
            dev_info = self.dbd.get_device_info(device_id)
            self.dbd.disconnectDB()
            if dev_info is None:
                return False, "Device not found",400
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, "Error connecting to the database",500
        
        # Connect to the database and fetch instanced tests for the device
        try:
            self.dbt.connectDB(self.db_file)
            instanced_tests = self.dbt.get_instanced_tests(device_id)
            self.dbt.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbt.disconnectDB()
            return False, "Error connecting to the database", 500
        
        return True, instanced_tests
        
    def handle_get_available_tests(self, device_id):
        
        # First, check that device exists
        try:
            self.dbd.connectDB(self.db_file)
            device_info = self.dbd.get_device_info(device_id)
            self.dbd.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, "Error connecting to the database", 500
        
        if device_info is None:
            return False, "Device not found", 400
        
        # Connect to the database and fetch instanced tests for the device
        try:
            self.dbt.connectDB(self.db_file)
            instanced_tests = self.dbt.get_available_tests(device_id)
            self.dbt.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbt.disconnectDB()
            return False, "Error connecting to the database", 500
        
        return True, instanced_tests, 200

    # handle the manage_device request from the user: returns device info, list of active tests for device, list of available (not active) tests for device, list of completed tests
    def handle_manage_device_request(self,device_id):
        try:
            self.dbd.connectDB(self.db_file)
            dev_info = self.dbd.get_device_info(device_id)
            self.dbd.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, "Error connecting to the database", 500
        
        if dev_info is None:
            return False, "Device not found", 400
        
        try:
            self.dbt.connectDB(self.db_file)
            # one active test per type
            active_tests = self.dbt.get_active_tests_limited(device_id)
            # all available tests for the device (not running or completed)
            available_tests = self.dbt.get_available_inactive_tests(device_id)
            # all completed (complete or failed) tests for the device (one per type)
            complete_tests = self.dbt.get_complete_tests_limited(device_id)
            self.dbt.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbt.disconnectDB()
            return False, "Error connecting to the database", 500
        message = {
            "dev_info": dev_info,
            "active_tests": active_tests,
            "available_tests": available_tests,
            "complete_tests":complete_tests
        }
        return True, message, 200

    # handle the manage_test request from the user: returns the active test (if any) and the list of past completed tests for that device for that specific test_type
    def handle_manage_test_request(self,device_id,test_type):
        try:
            self.dbd.connectDB(self.db_file)
            dev_info = self.dbd.get_device_info(device_id)
            self.dbd.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, "Error connecting to the database", 500
        
        if dev_info is None:
            return False, "Device not found", 400
        
        try:
            self.dbt.connectDB(self.db_file)
            test_type_info = self.dbt.get_test_type_info(test_type)
            
            if test_type_info is None:
                self.dbt.disconnectDB()
                return False, "Test type not found",400
            
            active_test = self.dbt.get_active_test_by_type(device_id, test_type)
            complete_tests = self.dbt.get_complete_tests_by_type(device_id, test_type)
            self.dbt.disconnectDB()
            
        except Exception as e:
            self.dbt.disconnectDB()
            print(f"Error connecting to the database: {e}")
            return False, "Error connecting to the database", 500

        message = {
            "active_test": active_test,
            "complete_tests":complete_tests
        }
        return True, message, 200

    # handle the periodical polling
    def handle_polling_instanced_test(self,instance_id):
        try:
            self.dbt.connectDB(self.db_file)
            active_test = self.dbt.get_test_info(instance_id=instance_id)
            self.dbt.disconnectDB()
            
            if active_test is None:
                return False, "Instanced test not found",400
            
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbt.disconnectDB()
            return False, "Error connecting to the database", 500
        
        
        active_test["output_data"] = json.loads(active_test.get("output_data","{}"))
        active_test["input_data"] = json.loads(active_test.get("input_data","{}"))

        message = {
            "active_test": active_test
        }
        return True, message, 200
    
    # handle the delete instance request for the instance_id: remove the instanced test
    def handle_delete_instance(self, instance_id):
        try:
            self.dbt.connectDB(self.db_file)
            self.dbt.delete_instanced_test(instance_id)
            self.dbt.disconnectDB()
            
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbt.disconnectDB()
            return False, "Error connecting to the database", 500
    
        return True, "Test deleted", 200
    
    # handle the delete device request for the device: remove all the instanced tests
    def handle_delete_device(self, device_id):

        # First, check that device exists
        try:
            self.dbd.connectDB(self.db_file)
            device_info = self.dbd.get_device_info(device_id)
            if device_info is None:
                self.dbd.disconnectDB()
                return False, "Device not found", 400
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, "Error connecting to the database", 500
        
        #  delete instances of the device
        try:
            self.dbt.connectDB(self.db_file)
            self.dbt.delete_instanced_tests_by_device(device_id)
            self.dbt.disconnectDB()
            
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbt.disconnectDB()
            return False, "Error connecting to the database", 500

        # delete the device
        try:
            self.dbd.connectDB(self.db_file)
            self.dbd.delete_device(device_id)
            self.dbd.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, "Error connecting to the database", 500
        
        return True, "Device deleted", 200

    # start regulation check for a specific device
    def handle_start_regulation_device(self, regulation_id, device_id):
        try:
            self.dbd.connectDB(self.db_file)
            def_info = self.dbd.get_device_info(device_id)
            self.dbd.disconnectDB()
            if def_info is None:
                return False, "Device not found",400
            
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, "Error connecting to the database", 500
        
        try:
            self.dbr.connectDB(self.db_file)
            regulations_info = self.dbr.get_regulation_info(regulation_id)
            self.dbr.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbr.disconnectDB()
            return False, "Error connecting to the database", 500

        try:
            self.dbt.connectDB(self.db_file)
            for test_type in regulations_info["associated_tests"]:
                #self.handle_new_test_request(device_id, test)
                
                if not self.dbt.is_test_available(device_id, test_type):
                    continue
            
                # Then check in the db that the test is not already running (if completed maybe you want to run it again)
                test_info = self.dbt.get_test_info(device_id = device_id, test_type = test_type)
                if test_info is not None and test_info["status"] not in ["failed","complete"]:
                    continue
        
                # If the test is available and not already running, insert it into the instanced_tests table
                # At the moment the test is added with status 'running' and step_number 1
                new_test = {
                    "device_id": device_id,
                    "test_type": test_type,
                    "status": "pending",
                    "step_number": 0,
                }
                self.dbt.insert_new_instanced_test(new_test)
            self.dbt.disconnectDB()
                
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbt.disconnectDB()
            return False, "Error connecting to the database", 500
        
        return True, "Regulations started", 200
        
    
    # start a regulation check for all devices
    def handle_start_regulation(self,regulation_id,devices=None):
        
        try:
            self.dbr.connectDB(self.db_file)
            regulation_info = self.dbr.get_regulation_info(regulation_id)
            if regulation_info is None:
                return False, "Regulation not found", 400
        
            self.dbr.enable_regulation(regulation_id)
            
            if not devices:
                devices = self.dbr.get_compatible_devices_for_regulation(regulation_id)
        
            self.dbr.disconnectDB()
            
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbr.disconnectDB()
            return False, "Error connecting to the database", 500
        
        # for all devices, start the regulation
        for device in devices:
            # Start regulation for each device
            _,_,_ = self.handle_start_regulation_device(regulation_id,device["dev_id"])
        
        return True, "Regulations started for all devices", 200
    
    def handle_get_regulations(self):
        # Get all regulations
        try:
            self.dbr.connectDB(self.db_file)
            regulations = self.dbr.get_regulations_list()
            if not regulations:
                self.dbr.disconnectDB()
                return [],[]
            
            for regulation in regulations:
                try:
                    regulation = self.dbr.get_regulation_attributes(regulation)
                except:
                    continue
        
            self.dbr.disconnectDB()
        
        except Exception as e:
            self.dbr.disconnectDB()
            return [],[]
        
        custom_regulations = [r for r in regulations if r.get("is_default", 1) == 0]
        default_regulations = [r for r in regulations if r.get("is_default", 1) == 1]
        
        return custom_regulations, default_regulations
    
    def handle_polling_regulation(self, regulation_id, extended_info = True):
        try:
            self.dbr.connectDB(self.db_file)
            regulation = self.dbr.get_regulation_info(regulation_id,extended_info=extended_info)
            if regulation is None:
                return False, "Regulation not found", 400
            if extended_info:
                regulation = self.dbr.get_regulation_attributes(regulation)
            self.dbr.disconnectDB()
        except:
            self.dbr.disconnectDB()
            return False, "Error connecting to the database", 500
    
        message = {
            "regulation": regulation
        }
        
        return True, message, 200
    
    def handle_download_device_report(self,device_id):
        try:
            self.dbd.connectDB(self.db_file)
            dev_info = self.dbd.get_device_info(device_id)
            self.dbd.disconnectDB()
            if dev_info is None:
                return False, "Device not found", 400
        
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbd.disconnectDB()
            return False, "Error connecting to the database", 500
            
        try:
            self.dbt.connectDB(self.db_file)
            
            # all completed (complete or failed) tests for the device (one per type)
            complete_tests = self.dbt.get_complete_tests_limited(device_id)
            self.dbt.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbt.disconnectDB()
            return False, "Error connecting to the database", 500
        
        try:
            self.dbr.connectDB(self.db_file)
            # get all regulations for the device
            regulations_tested = self.dbr.get_regulations_tested_for_device(device_id)
            self.dbr.disconnectDB()
            
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbr.disconnectDB()
            return False, "Error connecting to the database", 500
        
        message = {
            "dev_info": dev_info,
            "complete_tests":complete_tests,
            "regulations_tested": regulations_tested
        }
        return True, message, 200

    def handle_upload_regulation(self, pdf_file, regulations_folder):
        
        if pdf_file.filename == '':
            return False, "No selected file", 400
        
        # only pdf files
        if not pdf_file.filename.endswith('.pdf'):
            return False, "File must be a PDF", 400
        
        # save the file to the regulations folder
        file_path = os.path.join(regulations_folder, pdf_file.filename)
        try:
            pdf_file.save(file_path)
        except Exception as e:
            print(f"Error saving file: {e}")
            return False, "Error saving file", 500
        
        message = "File uploaded successfully"
        
        # get number of custom regulations
        try:
            self.dbr.connectDB(self.db_file)
            custom_regulations = self.dbr.get_custom_regulations_count()
            
            regulation = {
                "name":"Custom Regulation " + str(custom_regulations + 1),
                "file_name": pdf_file.filename,
                "enabled":0,
                "is_default":0,
                "custom_status":"pending"
            }
            self.dbr.insert_new_regulation(regulation)
            self.dbr.disconnectDB()
            
        except Exception as e:
            print(f"Error inserting regulation: {e}")
            self.dbr.disconnectDB()
            return False, "Error inserting regulation", 500
        
        return True, message, 200
    
    def handle_delete_regulation(self, regulation_id):
        try:
            self.dbr.connectDB(self.db_file)
            self.dbr.delete_regulation(regulation_id)
            self.dbr.disconnectDB()
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            self.dbr.disconnectDB()
            return False, "Error connecting to the database", 500
        
        return True, "Regulation deleted", 200