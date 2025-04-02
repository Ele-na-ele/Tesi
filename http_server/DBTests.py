from DatabaseConnection import DatabaseConnection
from utils import DictObj, getMacFromStr
#from WifiInfo import WifiInfo
from math import inf
from Shell import Shell
from re import sub
from os import remove
import configparser

config_file = "/home/fabio/Desktop/mulini/mulini-app/config.ini"

class DBTests(DatabaseConnection):
    def __init__(self, shell=Shell()):
        DatabaseConnection.__init__(self)
        config = configparser.ConfigParser()
        config.read(config_file)
        
        self.shell = shell
        
        self.interfaces = config['DHCP']['Interfaces']

    # get the list of available tests for a specific device (check by category and device type)
    def get_available_tests(self, device_id):
        query = """
            SELECT DISTINCT tt.*
            FROM Devices d
            JOIN Device_types dt ON d.dev_type = dt.dev_type_id
            JOIN Available_tests at
                ON at.dev_type = d.dev_type 
                OR at.dev_category = dt.category 
                OR at.dev_category = 'unknown'
            JOIN Test_types tt ON at.test_type = tt.test_type_id
            WHERE d.dev_id = ?
        """
        self.dictionaryCursor(True)
        query = self.executeSql(query, (device_id,))
        available_tests = [dict(d) for d in query]
        return available_tests

    def get_instanced_tests(self, device_id):
        query = """
            SELECT DISTINCT it.*
            FROM instanced_tests it
            JOIN devices d ON it.device_id = d.dev_id
            WHERE d.dev_id = ?
        """
        self.dictionaryCursor(True)
        query = self.executeSql(query, (device_id,))
        instanced_tests = [dict(d) for d in query]
        return instanced_tests

    def is_test_available(self, device_id, test_type):
        # Check if the test is available for the device
        available_tests = self.get_available_tests(device_id)
        is_available = len([test for test in available_tests if test['test_type_id'] == test_type]) > 0
        return is_available


    def add_new_test(self, device_id, test_type, status='pending'):
        # If the test is available and not already running, insert it into the instanced_tests table
        query = """
            INSERT INTO instanced_tests (device_id, test_type, start_time, step_number, status)
            VALUES (?, ?, datetime('now'), 0, 'pending')
        """
        self.executeSql(query, (device_id, test_type))
        
    # Update the test information in the instanced_tests table
    def update_test_info(self, device_id, test_type, status=None, step_number=None, result=None):
        # Dynamically build the query based on non-None parameters
        fields = []
        values = []
        
        if status is not None:
            fields.append("status = ?")
            values.append(status)
        if step_number is not None:
            fields.append("step_number = ?")
            values.append(step_number)
        if result is not None:
            fields.append("result = ?")
            values.append(result)

        # Ensure there is something to update
        if not fields:
            return
        
        query = f"""
            UPDATE instanced_tests
            SET {', '.join(fields)}
            WHERE device_id = ? AND test_type = ?
            ORDER BY start_time DESC
            LIMIT 1
        """
        values.extend([device_id, test_type])
        self.executeSql(query, tuple(values))
        
        
        
    def execute_new_test(self, device_id, test_type):
        # This function should execute the test on the device
        
        # Frist of all, check that the test is available for the device
        if not self.is_test_available(device_id, test_type):
            return False, "Test not available for this device"
        
        # Then check in the db that the test is not already running
        status,_ = self.get_test_status(device_id, test_type)
        if status is not None and status != "completed":
            return False, "Test already running"
        
        # If the test is available and not already running, insert it into the instanced_tests table
        # At the moment the test is added with status 'running' and step_number 1
        self.add_new_test(device_id, test_type, status='running')
        
        # Execute the test
        if test_type == "local_connectivity":
            # Execute the first step of local connectivity test
            result = "FIREWALL RULES OK"
            # Update test status based on first steps
            self.update_test_info(device_id, test_type, status='waiting', step_number=1, result=result)
            return True, result
            
        else:
            return True, "Test Started"




    def get_test_status(self, device_id, test_type):
        # Get the status of a specific test for a device
        query = """
            SELECT status, result
            FROM instanced_tests
            WHERE device_id = ? AND test_type = ?
            ORDER BY start_time DESC
            LIMIT 1
        """
        self.dictionaryCursor(True)
        self.executeSql(query, (device_id, test_type))
        status = self.cur.fetchone()
        
        if status:
            return status[0],status[1]
        else:
            return None,None
        





if __name__ == "__main__":
     #parse config file
    config = configparser.ConfigParser()
    config.read(config_file)
    db_file = config['DB']['DBFile']
    
    dbt = DBTests()
    dbt.connectDB(db_file)
    
    dev_id = 1
    at = dbt.get_available_tests(dev_id)
    print("Available tests: ",at)
    print("Instanced tests: ",dbt.get_instanced_tests(dev_id))
    print("Adding test local_connectivity")
    check, resp = dbt.execute_new_test(dev_id, "local_connectivity")
    print("Check: ",check)
    print("Response: ",resp)
    print("Instanced tests: ",dbt.get_instanced_tests(dev_id))
    
    dbt.disconnectDB()
    
    