from DatabaseConnection import DatabaseConnection
from math import inf
from Shell import Shell
import configparser
import json
import os

config_file = "/opt/mulini/config.ini"

class DBTests(DatabaseConnection):
    def __init__(self, shell=Shell()):
        DatabaseConnection.__init__(self)
        config = configparser.ConfigParser()
        config.read(config_file)
        
        self.shell = shell
        
        self.interfaces = config['DHCP']['Interfaces']

    # get the list of available tests for a specific device (check by category and device type) (Generic, NOT USED)
    def get_available_tests(self, device_id):
        
        #query = """
        #    SELECT DISTINCT tt.*
        #    FROM Devices d
        #    JOIN Device_types dt ON d.dev_type = dt.dev_type_id
        #    JOIN Available_tests at
        #        ON at.dev_type = d.dev_type 
        #        OR at.dev_category = dt.category 
        #        OR at.dev_category = 'unknown'
        #    JOIN Test_types tt ON at.test_type = tt.test_type_id
        #    WHERE d.dev_id = ?;
        #"""
        
        # new query to include only allowed tests and exclude those that are not allowed for the device
        query = """
            SELECT DISTINCT tt.*
            FROM Devices d
            JOIN Device_types dt ON d.dev_type = dt.dev_type_id
            JOIN Available_tests at
                ON at.dev_type = d.dev_type 
                OR at.dev_category = dt.category 
                OR at.dev_category = 'unknown'
            JOIN Test_types tt ON at.test_type = tt.test_type_id
            WHERE d.dev_id = ? AND at.allowed = 1 AND NOT EXISTS (
                SELECT 1 FROM Available_tests at2
                WHERE at2.test_type = tt.test_type_id
                AND (at2.dev_type = d.dev_type OR at2.dev_category = dt.category
                AND at2.allowed = 0))
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query, (device_id,))
        available_tests = [dict(d) for d in res]
        return available_tests

    # Get instanced tests. Only the most recent is returned per test_type (GENERIC, not used)
    def get_instanced_tests(self, device_id):
        query = """
            SELECT it.*, tt.*
            FROM instanced_tests it
            JOIN test_types tt ON it.test_type = tt.test_type_id
            WHERE it.device_id = ?
            AND it.start_time = (
                SELECT MAX(it2.start_time)
                FROM instanced_tests it2
                WHERE it2.device_id = it.device_id
                AND it2.test_type = it.test_type
            );
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query, (device_id,))
        instanced_tests = [dict(d) for d in res]
        return instanced_tests

    # Get active tests from instanced for that device (not complete), sorted by start_time (most recent first)
    def get_active_tests(self, device_id):
        query = """
            SELECT *
            FROM instanced_tests it
            JOIN test_types tt ON it.test_type = tt.test_type_id
            WHERE it.device_id = ? AND it.status != 'complete' AND it.status != 'failed'
            ORDER BY start_time DESC;
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query, (device_id,))
        active_tests = [dict(d) for d in res]
        for a in active_tests:
            try:
                a["output_data"] = json.loads(a.get("output_data","{}"))
            except json.JSONDecodeError:
                a["output_data"] = {}
            try:
                a["input_data"] = json.loads(a.get("input_data","{}"))
            except json.JSONDecodeError:
                a["input_data"] = {}
        return active_tests
    
    # Get active tests, only one test per type (the most recent by start_time)
    def get_active_tests_limited(self, device_id):
        query = """
            SELECT it.*, tt.*
            FROM instanced_tests it
            JOIN test_types tt ON it.test_type = tt.test_type_id
            WHERE it.device_id = ? AND it.status != 'complete' AND it.status != 'failed'
            AND it.start_time = (
                SELECT MAX(it2.start_time)
                FROM instanced_tests it2
                WHERE it2.device_id = it.device_id
                AND it2.test_type = it.test_type
                AND it2.status != 'complete' AND it2.status != 'failed'
            );
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query, (device_id,))
        active_tests = [dict(d) for d in res]
        for a in active_tests:
            try:
                a["output_data"] = json.loads(a.get("output_data","{}"))
            except json.JSONDecodeError:
                a["output_data"] = {}
            try:
                a["input_data"] = json.loads(a.get("input_data","{}"))
            except json.JSONDecodeError:
                a["input_data"] = {}
        return active_tests


    # Get all complete tests for that device, sorted by end_time (most recent by end_time first)
    def get_complete_tests(self, device_id): 
        query = """
            SELECT *
            FROM instanced_tests it
            JOIN test_types tt ON it.test_type = tt.test_type_id
            WHERE it.device_id = ? AND (it.status = 'complete' OR it.status = 'failed')
            ORDER BY end_time DESC;
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query, (device_id,))
        complete_tests = [dict(d) for d in res]
        for c in complete_tests:
            try:
                c["output_data"] = json.loads(c.get("output_data","{}"))
            except json.JSONDecodeError:
                c["output_data"] = {}
            try:
                c["input_data"] = json.loads(c.get("input_data","{}"))
            except json.JSONDecodeError:
                c["input_data"] = {}
        return complete_tests

    # Get complete (complete or failed) tests. Only the most recent (by end_time) is returned per test_type
    # Esclude tests that are already running
    def get_complete_tests_limited(self, device_id):
        query = """
            SELECT it.*, tt.*
            FROM instanced_tests it
            JOIN test_types tt ON it.test_type = tt.test_type_id
            WHERE it.device_id = ? AND (it.status = 'complete' OR it.status = 'failed')
            AND it.start_time = (
                SELECT MAX(it2.start_time)
                FROM instanced_tests it2
                WHERE it2.device_id = it.device_id
                AND it2.test_type = it.test_type
                AND (it2.status = 'complete' OR it2.status = 'failed')
            )
            AND NOT EXISTS ( SELECT 1 FROM instanced_tests it3
                            WHERE it3.device_id = it.device_id 
                            AND it3.test_type = it.test_type 
                            AND it3.status != 'complete' AND it3.status != 'failed' );
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query, (device_id,))
        complete_tests = [dict(d) for d in res]
        for c in complete_tests:
            try:
                c["output_data"] = json.loads(c.get("output_data","{}"))
            except json.JSONDecodeError:
                c["output_data"] = {}
            try:
                c["input_data"] = json.loads(c.get("input_data","{}"))
            except json.JSONDecodeError:
                c["input_data"] = {}
        return complete_tests

    
    # Get available tests for that device but that are not active or complete/failed
    def get_available_inactive_tests(self,device_id):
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
            AND NOT EXISTS ( SELECT 1 FROM instanced_tests it 
                            WHERE it.device_id = ? AND it.test_type = tt.test_type_id );
        """
        # new query to include only allowed tests and exclude those that are not allowed for the device
        query = """
            SELECT DISTINCT tt.*
            FROM Devices d
            JOIN Device_types dt ON d.dev_type = dt.dev_type_id
            JOIN Available_tests at
                ON at.dev_type = d.dev_type 
                OR at.dev_category = dt.category 
                OR at.dev_category = 'unknown'
            JOIN Test_types tt ON at.test_type = tt.test_type_id
            WHERE d.dev_id = ? AND at.allowed = 1
            AND NOT EXISTS (
                SELECT 1 FROM Available_tests at2
                WHERE at2.test_type = tt.test_type_id
                AND (at2.dev_type = d.dev_type OR at2.dev_category = dt.category
                AND at2.allowed = 0))
            AND NOT EXISTS ( SELECT 1 FROM instanced_tests it 
                            WHERE it.device_id = ? AND it.test_type = tt.test_type_id );
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query, (device_id,device_id,))
        available_inactive_tests = [dict(d) for d in res]
        return available_inactive_tests
        

    def get_active_test_by_type(self, device_id, test_type):
        # Get active tests of a specific type for the device
        query = """
            SELECT *
            FROM instanced_tests it
            JOIN test_types tt ON it.test_type = tt.test_type_id
            WHERE it.device_id = ? AND it.test_type = ? AND it.status != 'complete' AND it.status != 'failed'
            LIMIT 1;
        """
        data = (device_id, test_type,)
        self.dictionaryCursor(True)
        self.executeSql(query, data)
        active_test = self.cur.fetchone()
        if active_test:
            at = dict(active_test)
            at["output_data"] = json.loads(at.get("output_data","{}"))
            at["input_data"] = json.loads(at.get("input_data","{}"))
            return at
        else:
            return None
    
    # Get complete tests of a specific type for the device, sorted by end_time (most recent first)
    def get_complete_tests_by_type(self, device_id, test_type):
        query = """
            SELECT *
            FROM instanced_tests it
            JOIN test_types tt ON it.test_type = tt.test_type_id
            WHERE it.device_id = ? AND it.test_type = ? AND (it.status = 'complete' OR it.status = 'failed')
            ORDER BY end_time DESC;
        """
        data = (device_id, test_type,)
        self.dictionaryCursor(True)
        res = self.executeSql(query, data)
        complete_tests = [dict(d) for d in res]
        for c in complete_tests:
            try:
                c["output_data"] = json.loads(c.get("output_data","{}"))
            except json.JSONDecodeError:
                c["output_data"] = {}
            try:
                c["input_data"] = json.loads(c.get("input_data","{}"))
            except json.JSONDecodeError:
                c["input_data"] = {}
        return complete_tests

    
    # Check if the test is available for the device
    def is_test_available(self, device_id, test_type):
        available_tests = self.get_available_tests(device_id)
        is_available = len([test for test in available_tests if test['test_type_id'] == test_type]) > 0
        return is_available

    # If the test is available and not already running, insert it into the instanced_tests table
    def insert_new_instanced_test(self, new_test):
        
        device_id = new_test.get("device_id")
        test_type = new_test.get("test_type")
        status = new_test.get("status", "pending")
        step_number = int(new_test.get("step_number", 0))
        input_data = new_test.get("input_data", {})
        
        if isinstance(input_data, dict):
            input_data = json.dumps(input_data)
            
        query = """
            INSERT INTO instanced_tests (device_id, test_type, step_number, status, input_data)
            VALUES (?, ?, ?, ?, ?);
        """
        self.executeSql(query, (device_id, test_type, step_number, status, input_data))
        
    # Update the test information in the instanced_tests table
    def update_test_info(self, instance_id, status=None, step_number=None, result=None,input_data=None,output_data = None,start_time=None, end_time=None):
        # Dynamically build the query based on non-None parameters
        fields = []
        values = []
        
        if input_data is not None:
            fields.append("input_data = ?")
            if isinstance(input_data, dict):
                # Convert the dictionary to a JSON string
                input_data = json.dumps(input_data)
            values.append(input_data)
        
        if output_data is not None:
            fields.append("output_data = ?")
            if isinstance(output_data, dict):
                # Convert the dictionary to a JSON string
                output_data = json.dumps(output_data)
            values.append(output_data)

        updates = {
            "status": status,
            "step_number": step_number,
            "result": result,
            "input_data": input_data,
            "output_data": output_data,
            "start_time": start_time,
            "end_time": end_time
        }
    
        for field, value in updates.items():
            if value is not None:
                if value == "NULL":
                    fields.append(f"{field} = NULL")
                else:
                    fields.append(f"{field} = ?")
                    values.append(value)
        
        # Ensure there is something to update
        if not fields:
            return
        
        query = f"""
            UPDATE instanced_tests
            SET {', '.join(fields)}
            WHERE instance_id = ?;
        """
        values.append(instance_id)
        self.executeSql(query, tuple(values))
    
        
        
    
    
    
    
    # get data for instanced test, given its instance id or (device_id and test_type)
    def get_test_info(self, instance_id = None, device_id = None, test_type = None):
        if instance_id is not None:
            # Get the status of a specific test for a device
            query = """
                SELECT *
                FROM instanced_tests 
                JOIN test_types tt ON instanced_tests.test_type = tt.test_type_id
                WHERE instance_id = ?;
            """  
            data = (instance_id,)
        elif device_id is not None and test_type is not None:
            # Get the status of a specific test for a device
            query = """
                SELECT *
                FROM instanced_tests JOIN test_types tt ON instanced_tests.test_type = tt.test_type_id
                WHERE device_id = ? AND test_type = ?
                ORDER BY start_time DESC
                LIMIT 1;
                """
            data = (device_id, test_type)
        self.dictionaryCursor(True)
        self.executeSql(query, data)
        test_info = self.cur.fetchone()
        
        if test_info:
            return dict(test_info)
        else:
            return None
        
    def get_test_type_info(self, test_type):
        query = """
            SELECT *
            FROM test_types
            WHERE test_type_id = ?;
        """
        self.dictionaryCursor(True)
        self.executeSql(query, (test_type,))
        test_type_info = self.cur.fetchone()
        
        if test_type_info:
            return dict(test_type_info)
        else:
            return None
    
    def get_pending_tests(self):
        query = """
            SELECT *
            FROM instanced_tests
            WHERE status = 'pending';
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query)
        pending_tests = [dict(d) for d in res]
        return pending_tests

    def reset_scheduled_running_tests(self):
        query = """
            UPDATE instanced_tests
            SET status = 'pending'
            WHERE status = 'scheduled' or status = 'running';
        """
        self.executeSql(query)
        
    def delete_instanced_test(self, instance_id):
        query = """
            DELETE FROM instanced_tests
            WHERE instance_id = ?;
        """
        self.executeSql(query, (instance_id,))
    
    def delete_instanced_tests_by_device(self, device_id):
        query = """
            DELETE FROM instanced_tests
            WHERE device_id = ?;
        """
        self.executeSql(query, (device_id,))
    
    def get_regulation_info(self, regulation_id):
        query = """
            SELECT *
            FROM regulations
            WHERE id = ?;
        """
        self.dictionaryCursor(True)
        self.executeSql(query, (regulation_id,))
        regulation_info = self.cur.fetchone()
        
        if regulation_info:
            # Read the tests associated with the regulation and append as a list
            query_tests = """
                SELECT rt.test_type
                FROM regulation_tests rt
                WHERE rt.regulation_id = ?;
            """
            self.executeSql(query_tests, (regulation_id,))
            tests = [str(row) for row in self.cur.fetchall()]
            regulation_info["tests"] = tests
            return dict(regulation_info)
    
        else:
            return None
    
if __name__ == "__main__":
     #parse config file
    config = configparser.ConfigParser()
    config.read(config_file)
    try:
        basic_folder = config['GENERAL']['BasicFolder']
    except KeyError:
        basic_folder = os.path.dirname(os.path.abspath(__file__))
        
    db_file = basic_folder + "/" + config['DB']['DBFile']
    
    dbt = DBTests()
    dbt.connectDB(db_file)
    
    dev_id = 1
    at = dbt.get_available_tests(dev_id)
    print("Available tests: ",at)
    print("Instanced tests: ",dbt.get_instanced_tests(dev_id))
    
    print("Adding test local_connectivity")
    dbt.insert_new_test(dev_id, "local_connectivity")
    print("Instanced tests: ",dbt.get_instanced_tests(dev_id))
    
    print("Test info:", dbt.get_test_info(instance_id=1))
    dbt.disconnectDB()
    
    