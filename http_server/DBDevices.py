from DatabaseConnection import DatabaseConnection
from math import inf
from os import remove
import configparser
import subprocess

config_file = "/opt/mulini/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
iconDir = config['DATA']['IconsPath']
interfaces = [iface.strip() for iface in config['DHCP']['Interfaces'].split(",")]

# get all connected devices from all interfaces
def get_all_connected():
        connected_devs = []
        for iface in interfaces:
            conn_devs = get_connected_devices_from_iface(iface)
            if conn_devs != ['']:
                connected_devs += conn_devs
        return connected_devs

# get connected devices from the interface
def get_connected_devices_from_iface(iface):
    cmd = f"iw dev {iface} station dump | grep Station | awk '{{print $2}}'"
    conn_devs = subprocess.check_output(cmd, shell=True, text=True).splitlines()
    #print(conn_devs)
    return conn_devs
      
# set the device icon
# if the device has a custom icon, use it, otherwise use the default icon for the device type
def set_device_icon(device_obj):
    if device_obj.get("custom_icon_path",None):
        device_obj["icon"] = device_obj.get("custom_icon_path")
    else:
        device_obj["icon"] = iconDir + "/" + device_obj.get("icon_name")
    return device_obj

# set the device attributes: connected, icon, type, vendor
def configure_device_attributes(device_obj,connected_macs=None,debug=False):
    
    device_obj["connected"] = True #ONLY FOR DEBUGGING
    # set connected
    if not debug:
        if connected_macs is None:
            connected_macs = get_connected_devices_from_iface(device_obj.get("interface"))
        #set connected
        device_obj["connected"] = device_obj.get("mac") in connected_macs
    
    #set name (if custom set that)
    device_obj["name"] = device_obj.get("custom_name") if device_obj.get("custom_name","None") not in ["None","",None] else device_obj.get("name")
    
    #set icon
    device_obj = set_device_icon(device_obj)
    
    #set type 
    if not device_obj.get("dev_type",None):
        device_obj["dev_type"] = 'unknown_device'
        
    #set vendor
    if device_obj.get("vendor","None") in [None,"","None"]:
        device_obj["vendor"] = device_obj.get("mac_vendor") if device_obj.get("mac_vendor","None") not in ["None","",None] else "Unknown"
        
    
        
        
    return device_obj

class DBDevices(DatabaseConnection):
    def __init__(self, debug=True):
        DatabaseConnection.__init__(self)
        self.debug = debug
        
    def get_device_list(self):
        self.dictionaryCursor(True)

        query = """
                SELECT *
                FROM devices
                LEFT JOIN device_types ON devices.dev_type = device_types.dev_type_id
                WHERE devices.active = 1
                ORDER BY dev_type DESC;
            """

        self.dictionaryCursor(True)
        res = self.executeSql(query)
        device_list = []
        connected_macs = get_all_connected()
        for d in res:
            d = dict(d)
            d = configure_device_attributes(d, connected_macs,debug=self.debug)
            device_list.append(d)
        return device_list

    #delete device
    def delete_device(self, device_id):
        sqlString = """ 
                    DELETE FROM devices
                    WHERE dev_id = ? ; """

        data = (device_id,)
        self.executeSql(sqlString, data)


    def set_new_icon(self, device_id, file):
        filename = self.iconDir + '/custom-icons/' + device_id + '.png'
        file.save(filename)
        self.update_device_info(device_id, custom_icon_path=filename)

    def delete_custom_icon(self, device_id):
        filename = self.iconDir + "/custom-icons/" + device_id + '.png'
        remove(filename)
        self.update_device_info(device_id, custom_icon_path="NULL")
        
        
    # Update the test information in the instanced_tests table
    def update_device_info(self, device_id, name=None, custom_name=None, interface=None, dev_type=None, ip=None, dhcp_name=None, last_dhcp_date=None, custom_icon_path=None, mac_vendor=None):
        # Dynamically build the query based on non-None parameters
        fields = []
        values = []
        
        updates = {
            "name": name,
            "custom_name": custom_name,
            "interface": interface,
            "dev_type": dev_type,
            "ip": ip,
            "dhcp_name": dhcp_name,
            "last_dhcp_date": last_dhcp_date,
            "custom_icon_path": custom_icon_path,
            "mac_vendor": mac_vendor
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
            UPDATE devices
            SET {', '.join(fields)}
            WHERE device_id = ?;
        """
        values.append(device_id)
        self.executeSql(query, tuple(values))

    # read device info from its id
    def get_device_info(self, device_id):
        # Connect to the database and fetch the device info
        self.dictionaryCursor(True)
        query = """
            SELECT *
            FROM devices d
            LEFT JOIN device_types dt
            ON d.dev_type = dt.dev_type_id
            WHERE dev_id = ?
        """
        self.executeSql(query, (device_id,))
        device_info = self.cur.fetchone()
    
        if device_info:
            dev_obj = dict(device_info)
            dev_obj = configure_device_attributes(dev_obj,debug=self.debug)
            return dev_obj
        else:
            return None
        
  
            

if __name__ == "__main__":
    config = configparser.ConfigParser()
    config.read(config_file)
    db_file = config['DB']['DBFile']
    
    
    dbd = DBDevices()
    dbd.connectDB(db_file)
    """
    d = dbd.loadDevices()
    devs = d.get()
    for d in devs:
        print(d)
    """
    #d.getConnected()
    """
    d = Devices(defaultIconDir='tests/', shell=Shell(active=False))
    d.connectDB("tests/moniotr.db.test")
    d.loadDevices()
    assert(len(d.get()) == 4)

    d.loadLocations()
    d.loadDestinations()

    d.loadDeviceMetrics()
    dev = d.devices['20:df:b9:ab:90:42']

    d.block('20:df:b9:ab:90:42', 'www.google.com')
    d.allow('20:df:b9:ab:90:42', 'www.google.com')

    d.updateConnected()
    connected = []
    for dev in d.get():
        if dev.connected:
            connected.append(dev.mac_address)
    assert(connected.sort() == d.getConnected().sort())
    d.deactivate('20:df:b9:ab:90:42')
    assert(d.devices['20:df:b9:ab:90:42'].activated == False)
    d.activate('20:df:b9:ab:90:42')
    assert(d.devices['20:df:b9:ab:90:42'].activated == True)
    d.disconnectDB()
    """
    
    print(dbd.get_device_list())
    get_all_connected()