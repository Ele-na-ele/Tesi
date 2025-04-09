from DatabaseConnection import DatabaseConnection
from utils import DictObj, getMacFromStr
#from WifiInfo import WifiInfo
from math import inf
from Shell import Shell
from re import sub
from os import remove
import configparser

config_file = "/opt/mulini/config.ini"


def get_connected_macs(shell,iface):
    # command: iw dev wlan0 station dump | grep Station | awk '{print $2}'
    conn_devs = shell.execute(["iw", "dev" ,iface, "station", "dump", "|", "grep", "Station", "|", "awk", "'{print $2}'"]).split("\n")
    return conn_devs

class Devices(DatabaseConnection):
    def __init__(self, shell=Shell()):
        DatabaseConnection.__init__(self)
        config = configparser.ConfigParser()
        config.read(config_file)
        
        self.shell = shell
        
        
        self.iconDir = config['DATA']['IconsPath']
        self.interfaces = [iface.strip() for iface in config['DHCP']['Interfaces'].split(",")]
        self.devices = {}

    def loadDevices(self):
        self.dictionaryCursor(True)

        sqlString = """ SELECT
                            *
                        FROM
                            devices
                        LEFT JOIN
                            device_types
                        ON
                            devices.dev_type = device_types.dev_type_id
                        ORDER BY
                            dev_type
                        DESC; """

        query = self.executeSql(sqlString)

        self.devices = {}
        for d in query:
            dev_id = d['dev_id']
            self.devices[dev_id] = Device(dict(d))
            self.devices[dev_id].setIcon(self.iconDir)

        self.updateConnected()
        return self


    #get connected devices mac addresses
    def getConnected(self):
        connected_devs = []
        for iface in self.interfaces:
            conn_devs = get_connected_macs(self.shell,iface)
            if conn_devs != ['']:
                connected_devs += conn_devs

        return connected_devs
    
    #update connected devices
    def updateConnected(self):
        conn_devs = self.getConnected()
        for d in self.get():
            d.connected = True
            """
            if d.mac in conn_devs:
                d.connected = True
            else:
                d.connected = False
            """
        #print(conn_devs)
    # get the list of devices
    def get(self):
        return list(self.devices.values())

    # enumerate the devices: return i,d 
    def enumerate(self):
        res = []
        for i, d in enumerate(self.get()):
            res.append((i, d))
        return res

    # number of devices
    def count(self):
        return len(self.devices.values())

    # update params
    def update(self, command, data):
        if data:
            mac = getMacFromStr(command)[0]
            d = self.devices[mac]
            if 'new_name' in command:
                self._setName(d, data)
            elif 'new_type' in command:
                self._setType(d, data)
            elif 'uploaded' in command:
                self._setNewIcon(d, data)
            elif 'delete_icon' in command:
                self._deleteIcon(d, data)
            else:
                raise Exception("Unknown Command received", command)

    #delete device
    def deleteDevice(self, device_id):
        sqlString = """ DELETE FROM
                            devices
                        WHERE
                            dev_id = :dev_id ; """

        data = {"dev_id": device_id}
        self.executeSql(sqlString, data)

        if device_id in self.devices:
            del self.devices[device_id]
            
    def _setName(self, device, name):
        if device.custom_name == name:
            return

        name = sub(r'[^\w]', '-', name)

        sqlString = """ UPDATE
                            device
                        SET
                            custom_name = :newName,
                        WHERE
                            dev_id = :dev_id ; """

        data = {"dev_id": device.id, "newName": name}
        self.executeSql(sqlString, data)
        print("Updating device name", device.mac, name)


    def _setType(self, device, deviceType):
        if device.dev_type == deviceType:
            return

        sqlString = """ UPDATE 
                            device
                        SET
                            dev_type = :deviceType
                        WHERE
                            dev_id = :dev_id ; """
        device.dev_type = deviceType

        print("Updating device type", device.mac, deviceType)

        self.executeSql(sqlString, {"deviceType": 'NULL',"dev_id": device.mac})


    def _setNewIcon(self, device, file):
        dev_id = device.id

        filename = self.iconDir + '/custom-icons/' + dev_id + '.png'
        file.save(filename)

        sqlString = """ UPDATE
                            device
                        SET
                            custom_icon_path = :icon_path
                        WHERE
                            dev_id = :dev_id; """

        self.executeSql(sqlString, {"dev_id": device.id, "icon_path": filename})

        device.custom_icon = True
        device.setIcon(self.iconDir)
        print("Updating device icon", device.mac, filename)


    def _deleteIcon(self, device, _):
        filename = self.iconDir + "/custom-icons/" + device.id + '.png'
        remove(filename)

        sqlString = """ UPDATE
                            device
                        SET
                            custom_icon_path = NULL
                        WHERE
                            dev_id = :dev_id ;"""

        self.executeSql(sqlString, {"dev_id": device.id})
        print("Deleting device icon", device.mac, filename)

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
            dev_obj = Device(dict(device_info))
            dev_obj.setIcon(self.iconDir)
            dev_obj.updateConnected()
            return dev_obj
        else:
            return None


class Device(DictObj):

    def __init__(self, dictionary):
        DictObj.__init__(self, dictionary)
        self.connected = False
        self.activated = True
        self.configureAttributes()


    def configureAttributes(self):
        if not self.dev_type:
            self.dev_type = 'unknown'
        if not self.vendor:
            if not self.mac_vendor:
                self.vendor = 'unknown'
            else:
                self.vendor = self.mac_vendor


    def setIcon(self, iconDir):
        if self.custom_icon_path:
            self.icon = self.custom_icon_path
        else:
            self.icon = iconDir + "/" + self.icon_name

    def updateConnected(self):
        connected_devs = get_connected_macs(shell=Shell(), iface=self.interface)
        if self.mac in connected_devs:
            self.connected = True
        else:
            self.connected = False

if __name__ == "__main__":
    config = configparser.ConfigParser()
    config.read(config_file)
    db_file = config['DB']['DBFile']
    
    
    dbd = Devices()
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
    
    print(dbd.get_device_info(1))