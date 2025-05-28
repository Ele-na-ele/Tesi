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
            SELECT d.*, dt.category
            FROM regulation_compatibility rc
            JOIN devices d ON rc.dev_type = d.dev_type
            JOIN device_types dt ON d.dev_type = dt.dev_type_id
            WHERE rc.regulation = ? AND rc.compatible = 1;
            
        
        
        """
        self.dictionaryCursor(True)
        self.executeSql(query, (regulation_id,))
        devices = []
        for d in self.cur.fetchall():
            d = dict(d)
            print(d)
            d = configure_device_attributes(d, debug=self.debug)
            
        return devices
    
    
    
    
    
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
    
    