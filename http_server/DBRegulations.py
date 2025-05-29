from DatabaseConnection import DatabaseConnection
import configparser
from DBDevices import configure_device_attributes

config_file = "/opt/mulini/config.ini"

class DBRegulations(DatabaseConnection):
    def __init__(self,debug=True):
        DatabaseConnection.__init__(self)
        config = configparser.ConfigParser()
        config.read(config_file)
        self.debug = debug

    # get the list of all regulations
    def get_regulations_list(self):
        query = """
            SELECT *
            FROM regulations r
            ORDER BY r.name;
        """
        self.dictionaryCursor(True)
        res = self.executeSql(query)
        regulations = [dict(d) for d in res]
        return regulations

    # get information on a regulation with all the tests associated with it    
    def get_regulation_info(self, regulation_id):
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
            # Read the tests associated with the regulation and append as a list
            query_tests = """
                SELECT rt.test_type
                FROM regulations_tests rt
                WHERE rt.regulation_id = ?;
            """
            self.executeSql(query_tests, (regulation_id,))
            tests = [str(row["test_type"]) for row in self.cur.fetchall()]
            regulation_info["associated_tests"] = tests
            return dict(regulation_info)
    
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
        
    # FIX
    def get_compatible_devices_for_regulation(self, regulation_id):
        query = """
            SELECT d.*, dt.type_name,dt.vendor,dt.category,dt.icon_name
            FROM regulations_compatibility rc
            JOIN devices d
                ON rc.device_type = d.dev_type
                OR rc.dev_category = d.category 
                OR rc.dev_category = 'unknown'
            JOIN device_types dt 
                ON d.dev_type = dt.dev_type_id
            WHERE rc.compatible = 1 AND rc.regulation_id = ?
            AND NOT EXISTS (
                SELECT 1 
                FROM regulations_compatibility rc2
                JOIN devices d2 
                    ON rc2.device_type = d2.dev_type
                    OR rc2.dev_category = d2.category 
                    OR rc2.dev_category = 'unknown'
                JOIN device_types dt2 
                    ON d2.dev_type = dt2.dev_type_id
                WHERE 
                    d2.dev_id = d.dev_id
                    AND rc2.regulation_id = rc1.regulation_id
                    AND rc2.compatible = 0
            );
        """
        self.dictionaryCursor(True)
        self.executeSql(query, (regulation_id,))
        devices = []
        for d in self.cur.fetchall():
            d = dict(d)
            d = configure_device_attributes(d, debug=self.debug)
            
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
                    SELECT status,result
                    FROM instanced_tests
                    WHERE device_id = ? AND test_type = ?;
                """
                self.dictionaryCursor(True)
                self.executeSql(query, (device_id, test))
                status = self.cur.fetchone()
                if not status:
                    test_status.append("not_run")
                else:
                    test_status.append(status["status"])
           
            if "failed" in test_status:
                return "failed"
            
            # return running if atleast one test is running or if atleast a test is complete but not all
            if "running" in test_status or (0 < test_status.count("complete") < len(tests)):
                return "running"    
            
            if (test_status.count("scheduled") + test_status.count("pending") + test_status.count("not_run")) == len(tests):
                return "pending"
            
            if test_status.count("complete") == len(tests):
                if test_res.count("compliant") == len(test_res):
                    return "compliant"
                else:
                    return "non_compliant"
            
            return "unknown"
    
if __name__ == "__main__":
     #parse config file
    config = configparser.ConfigParser()
    config.read(config_file)
    db_file = config['DB']['DBFile']
    
    dbr = DBRegulations()
    dbr.connectDB(db_file)

    all_regs = dbr.get_regulations_list()
    print("All regulations: ", all_regs)
    reg = dbr.get_regulation_info("gdpr")
    print("Regulation info: ",reg)
    
    dbr.disconnectDB()
    
    