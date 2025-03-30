from DatabaseConnection import DatabaseConnection
from utils import DictObj, getMacFromStr
#from WifiInfo import WifiInfo
from math import inf
from Shell import Shell
from re import sub
from os import remove
import configparser

config_file = "/home/fabio/Desktop/mulini/mulini-app/config.ini"

class Devices():
    def __init__(self, db_conn = None, shell=Shell()):
        config = configparser.ConfigParser()
        config.read(config_file)
        self.db_conn = db_conn
        if not db_conn:
            db_file = config["DB"]["DBFile"]
            self.db_conn = DatabaseConnection()
            self.db_conn.connectDB(db_file)
            
        self.shell = shell
        
        
        self.iconDir = config['Data']['IconsPath']
        self.interfaces = config['DHCP']['Interfaces']
        self.devices = {}

    def loadDevices(self):
        self.db_conn.dictionaryCursor(True)

        sqlString = """ SELECT
                            *
                        FROM
                            devices
                        LEFT JOIN
                            device_types
                        ON
                            devices.device_type_name = device_types.name
                        ORDER BY
                            device_type_name
                        DESC; """

        query = self.db_conn.executeSql(sqlString)

        for d in query:
            dev_id = d['id']
            self.devices[dev_id] = Device(dict(d))
            self.devices[dev_id].setIcon(self.iconDir)

        return self

    def getConnected(self):
        #wifi = WifiInfo().loadConfig().config
        
        #connected = self.shell.execute(["arp", "-i", wifi.interface])
        
        connected_devs = []
        for iface in self.interfaces:
            print(iface)
        #connected_devs = self.shell.execute(["","",]).split("\n")
        #macs = getMacFromStr(connected)
        #return macs

    def updateConnected(self):
        conn = self.getConnected()
        for d in self.get():
            if d.mac in conn:
                d.connected = True
            else:
                d.connected = False


    def get(self):
        return list(self.devices.values())


    def enumerate(self):
        res = []
        for i, d in enumerate(self.get()):
            res.append((i, d))
        return res


    def count(self):
        return len(self.devices.values())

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


    def _setName(self, device, name):
        if device.custom_name == name:
            return

        name = sub(r'[^\w]', '-', name)

        sqlString = """ UPDATE
                            device
                        SET
                            custom_name = :newName,
                        WHERE
                            id = :dev_id ; """

        data = {"dev_id": device.id, "newName": name}
        self.executeSql(sqlString, data)
        print("Updating device name", device.mac, name)


    def _setType(self, device, deviceType):
        if device.device_type == deviceType:
            return

        sqlString = """ UPDATE 
                            device
                        SET
                            device_type_name = :deviceType
                        WHERE
                            id = :dev_id ; """
        device.device_type = deviceType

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
                            id = :dev_id; """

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
                            id = :dev_id ;"""

        self.executeSql(sqlString, {"dev_id": device.id})
        print("Deleting device icon", device.mac, filename)



class Device(DictObj):

    def __init__(self, dictionary):
        DictObj.__init__(self, dictionary)
        self.connected = False
        self.configureAttributes()


    def configureAttributes(self):
        if not self.device_type_name:
            self.device_type_name = 'unknown'
        if not self.vendor:
            if not self.mac_vendor:
                self.vendor = 'unknown'
            else:
                self.vendor = self.mac_vendor


    def setIcon(self, iconDir):
        self.icon = iconDir
        if self.custom_icon_path:
            self.icon += 'custom-icons/' + self.mac
        else:
            self.icon += 'default-icons/' + self.device_type_name
        self.icon += '.png'


if __name__ == "__main__":
    d = Devices()
    d = d.loadDevices()
    devs = d.get()
    for d in devs:
        print(d)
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
    
    