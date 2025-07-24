from DatabaseConnection import DatabaseConnection
import configparser
from DBDevices import configure_device_attributes
import json, os

config_file = "/opt/mulini/config.ini"

class DBRegulations(DatabaseConnection):
    def __init__(self,debug=True):
        DatabaseConnection.__init__(self)
        self.config = configparser.ConfigParser()
        self.config.read(config_file)
        self.debug = debug

    # get the list of all regulations
    def get_regulations_list(self,extended_info = False):
        query = """
            SELECT *
            FROM regulations r
            ORDER BY r.regulation_id;
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query)
        regulations = [self.get_regulation_attributes(dict(r)) if extended_info else dict(r) for r in res]
        return regulations

    # get information on a regulation with all the tests associated with it    
    def get_regulation_info(self, regulation_id, extended_info=True):
        query = """
            SELECT *
            FROM regulations
            WHERE regulation_id = ?;
        """
        self.dictionaryCursor(True)
        self.executeSql(query, (regulation_id,))
        regulation_info = self.cur.fetchone()
        
        if regulation_info:
            regulation_info = dict(regulation_info)
            if extended_info:
                # Read the tests associated with the regulation and append as a list
                query_tests = """
                    SELECT rt.test_type
                    FROM regulations_tests rt
                    WHERE rt.regulation_id = ?;
                """
                self.executeSql(query_tests, (regulation_id,))
                tests = [str(row["test_type"]) for row in self.cur.fetchall()]
                regulation_info["associated_tests"] = tests
                
                regulation_info = self.get_regulation_attributes(regulation_info)
            
            return regulation_info
        else:
            return None
    
    def get_regulation_tests(self, regulation_id):
        query = """
            SELECT rt.test_type
            FROM regulations_tests rt
            WHERE rt.regulation_id = ?;
        """
        self.dictionaryCursor(True)
        self.executeSql(query, (regulation_id,))
        tests = [str(row["test_type"]) for row in self.cur.fetchall()]
        return tests

    # enable a regulation by setting its 'enabled' field to 1
    def enable_regulation(self, regulation_id):
        query = """
            UPDATE regulations
            SET enabled = 1
            WHERE regulation_id = ?;
        """
        self.executeSql(query, (regulation_id,))
        

    def get_compatible_devices_for_regulation(self, regulation_id):
        query = """
            SELECT d.dev_id, d.name, d.custom_name, d.custom_icon_path, d.dev_type, dt.icon_name
            FROM regulation_compatibility rc
            JOIN device_types dt
                ON rc.dev_type = dt.dev_type_id
                OR rc.dev_category = dt.category 
                OR rc.dev_category = 'unknown'
            JOIN devices d
                ON d.dev_type = dt.dev_type_id
            WHERE rc.compatible = 1 AND rc.regulation_id = ?
            AND NOT EXISTS (
                SELECT 1 
                FROM regulation_compatibility rc2
                JOIN device_types dt2
                    ON rc2.dev_type = dt2.dev_type_id
                    OR rc2.dev_category = dt2.category 
                    OR rc2.dev_category = 'unknown'
                JOIN devices d2 
                    ON d2.dev_type = dt2.dev_type_id
                WHERE 
                    d2.dev_id = d.dev_id
                    AND rc2.regulation_id = rc.regulation_id
                    AND rc2.compatible = 0
            );
        """
        self.dictionaryCursor(True)
        self.executeSql(query, (regulation_id,))
        devices = []
        for d in self.cur.fetchall():
            d = dict(d)
            d = configure_device_attributes(d, debug=self.debug)
            devices.append(d)
        return devices
    
    
    def get_regulation_status(self, regulation_id, device_id=None):
        if device_id is None:
            devices = self.get_compatible_devices_for_regulation(regulation_id)
            for d in devices:
                d["status"] = self.get_regulation_status(regulation_id, d["dev_id"])
            return devices
        else:
            tests = self.get_regulation_tests(regulation_id)
            test_res = []
            test_status = []
            for test in tests:
                query = """
                    SELECT status, output_data
                    FROM instanced_tests
                    WHERE device_id = ? AND test_type = ?
                    ORDER BY start_time DESC
                    LIMIT 1;
                """
                self.dictionaryCursor(True)
                self.executeSql(query, (device_id, test))
                test_row = self.cur.fetchone()
                if not test_row:
                    test_status.append("not_run")
                else:
                    test_status.append(test_row["status"])
                    if test_row["status"] == "complete":
                        output_data = json.loads(test_row["output_data"])
                        test_res.append("compliant" if output_data.get("res",{}).get("test_result","no")=="yes" else "non_compliant")
           
            # if atleast one test was not run, return not_run
            if "not_run" in test_status:
                return "not_run"
            
            if "failed" in test_status:
                return "failed"
            
            # return running if atleast one test is running or if atleast a test is complete but not all
            if "running" in test_status or (0 < test_status.count("complete") < len(test_status)):
                return "running"
            
            # all are scheduled or pending or not_run (return pending)
            if (test_status.count("scheduled") + test_status.count("pending") + test_status.count("not_run")) == len(tests):
                return "pending"
            
            # all tests are complete
            if test_status.count("complete") == len(tests):
                # all compliant
                if test_res.count("compliant") == len(test_res):
                    return "compliant"
                else:
                    # atleast one was not compliant
                    return "non_compliant"
            
            return "unknown"
        
    def get_regulation_attributes(self,regulation):
        compatible_devs = self.get_compatible_devices_for_regulation(regulation["regulation_id"])
        regulation["devices"] = compatible_devs
        
        #set display_name
        if regulation.get("name","")!="":
            regulation["display_name"] = regulation["name"].strip()
            if regulation.get("full_name","") != "" and regulation.get("full_name","") != regulation["name"]:
                regulation["display_name"] += " ("+regulation["full_name"].strip()+")"
        else:
            regulation["display_name"] = regulation["full_name"].strip() if regulation["full_name"] else "Unnamed Regulation"
        
        #set file_path
        if regulation.get("file_name","") != "":
            try:
                basic_folder = self.config["GENERAL"]["BasicFolder"]
            except:
                basic_folder = os.path.dirname(os.path.abspath(__file__))
            regulation["file_path"] = basic_folder + "/regulations/"+ regulation.get("file_name", "")
        
        #set status
        for dev in compatible_devs:
            if regulation.get("enabled", 0) == 1:
                dev["status"] = self.get_regulation_status(regulation["regulation_id"], dev["dev_id"])
            else:
                dev["status"] = "disabled"
        
        #set device info
        regulation["n_comp"] = len([dev for dev in compatible_devs if dev.get("status","") == "compliant"])
        regulation["n_non_comp"] = len([dev for dev in compatible_devs if dev.get("status","") == "non_compliant"])
        regulation["n_review"] = len([dev for dev in compatible_devs if dev.get("status","") in ["pending","failed","running"]])
    
        return regulation
    
    def insert_new_regulation(self, regulation):
        name = regulation.get("name", "")
        full_name = regulation.get("full_name", "")
        description = regulation.get("description","")
        full_description = regulation.get("full_description", "")
        url = regulation.get("url", "")
        file_name = regulation.get("file_name", "")
        enabled = regulation.get("enabled", 0)
        is_default = regulation.get("is_default", 0)
        custom_status = regulation.get("custom_status", "complete")
        custom_message = regulation.get("custom_message", "")
        
        query = """
            INSERT INTO regulations (name, full_name, description, full_description, url, file_name, enabled, is_default, custom_status, custom_message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        self.executeSql(query, (name, full_name, description, full_description, url, file_name, enabled, is_default, custom_status, custom_message))
        
            
    def get_custom_regulations_count(self):
        query = """
            SELECT COUNT(*) as count
            FROM regulations
            WHERE is_default = 0;
        """
        self.dictionaryCursor(True)
        self.executeSql(query)
        result = self.cur.fetchone()
        return result["count"] if result else 0

    def delete_regulation(self, regulation_id):
        # Delete the regulation from the regulations table and its associated tests and compatibility
        # Delete associated tests
        query_tests = """
            DELETE FROM regulations_tests
            WHERE regulation_id = ?;
        """
        self.executeSql(query_tests, (regulation_id,))

        # Delete associated compatibility entries
        query_compat = """
            DELETE FROM regulation_compatibility
            WHERE regulation_id = ?;
        """
        self.executeSql(query_compat, (regulation_id,))

        # Delete the regulation itself
        query_reg = """
            DELETE FROM regulations
            WHERE regulation_id = ?;
        """
        self.executeSql(query_reg, (regulation_id,))
    
    def get_pending_regulations(self):
        query = """
            SELECT *
            FROM regulations
            WHERE custom_status = 'pending'
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query)
        pending_regulations = [dict(d) for d in res]
        return pending_regulations

    
    
    # Update the regulation information based on the provided keyword arguments
    def update_regulation_info(self, regulation_id, **kwargs):
        accepted_keys = ["name", "full_name", "description", "full_description", "url", "file_name", "enabled", "is_default", "custom_status","custom_message"]
        kwargs = {key: value for key, value in kwargs.items() if key in accepted_keys}
        set_clause = ", ".join([f"{key} = ?" for key in kwargs.keys()])
        values = list(kwargs.values())
        values.append(regulation_id)
        
        query = f"""
            UPDATE regulations
            SET {set_clause}
            WHERE regulation_id = ?;
        """
        self.executeSql(query, tuple(values))

    def reset_scheduled_running_regulations(self):
        query = """
            UPDATE regulations
            SET custom_status = 'pending'
            WHERE custom_status = 'scheduled' or custom_status = 'running';
        """
        self.executeSql(query)
        
    
    def get_compatible_regulations_for_device(self, device_id):
        # Get the list of compatible regulations for the device
        query = """
            SELECT DISTINCT r.*
            FROM Devices d
            JOIN Device_types dt ON d.dev_type = dt.dev_type_id
            JOIN regulation_compatibility rc
                ON rc.dev_type = d.dev_type 
                OR rc.dev_category = dt.category 
                OR rc.dev_category = 'unknown'
            JOIN Regulations r ON r.regulation_id = rc.regulation_id
            WHERE d.dev_id = ? AND rc.compatible = 1 AND NOT EXISTS (
                SELECT 1 FROM regulation_compatibility rc2
                WHERE rc2.regulation_id = r.regulation_id
                AND (rc2.dev_type = d.dev_type OR rc2.dev_category = dt.category
                AND rc2.compatible = 0))
        """
        self.dictionaryCursor(True)
        self.executeSql(query, (device_id,))
        regulations = [dict(r) for r in self.cur.fetchall()]
        return regulations
    
    def get_regulations_tested_for_device(self, device_id):
        # Get the list of regulations available for the device
        regulations = self.get_compatible_regulations_for_device(device_id)
        tested_regulations = []
        for reg in regulations:
            reg_info = self.get_regulation_info(reg["regulation_id"], extended_info=False)
            if reg_info:
                reg_status = self.get_regulation_status(reg["regulation_id"], device_id)
                if reg_status != "not_run":
                    reg["status"] = reg_status
                    tested_regulations.append(reg)
        return tested_regulations
    
    
if __name__ == "__main__":
     #parse config file
    config = configparser.ConfigParser()
    config.read(config_file)
    
    try:
        basic_folder = config['GENERAL']['BasicFolder']
    except KeyError:
        basic_folder = os.path.dirname(os.path.abspath(__file__))
        
    db_file = basic_folder + "/" + config['DB']['DBFile']
    
    
    dbr = DBRegulations()
    dbr.connectDB(db_file)
    """
    all_regs = dbr.get_regulations_list()
    print("All regulations: ", all_regs)
    reg = dbr.get_regulation_info("gdpr")
    print("Regulation info: ",reg)
    """
    
    rs = dbr.get_regulations_tested_for_device(24)
    for r in rs:
        print(f"Regulation: {r.get('regulation_id')} {r.get('name')} Status: {r.get('status', 'unknown')}")
    
    dbr.disconnectDB()
    
    