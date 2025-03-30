from DatabaseConnection import DatabaseConnection
from utils import DictObj, getMacFromStr
from WifiInfo import WifiInfo
from math import inf
from Shell import Shell
from re import sub
from os import remove


class Devices():

    def __init__(self, defaultIconDir='static/', db_conn = DatabaseConnection(), shell=Shell()):
        self.db_conn = db_conn
        self.shell = shell
        self.iconDir = defaultIconDir
        self.devices = {}

    def loadDevices(self):
        self.db_conn.dictionaryCursor(True)

        sqlString = """ SELECT
                            *
                        FROM
                            device
                        LEFT JOIN
                            device_type
                        ON
                            device.device_type_name = device_type.name
                        ORDER BY
                            device_type
                        DESC; """

        query = self.db_conn.executeSql(sqlString)

        for d in query:
            mac = d['mac']
            self.devices[mac] = Device(dict(d))
            self.devices[mac].setIcon(self.iconDir)

        return self

    def getConnected(self):
        wifi = WifiInfo().loadConfig().config
        connected = Shell().execute(["arp", "-i", wifi.interface])
        macs = getMacFromStr(connected)
        return macs

    def updateConnected(self):
        conn = self.getConnected()
        for d in self.get():
            if d.mac_address in conn:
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
            elif 'block_new_domain' in command:
                self._blockNewDomain(d, data)
            elif 'set_default_blocking_policy' in command:
                self._setDefaultBlockingPolicy(d, data)
            else:
                raise Exception("Unknown Command received", command)


    def _setName(self, device, name):
        if device.user_given_name == name:
            return

        name = sub(r'[^\w]', '-', name)

        sqlString = """ UPDATE
                            device
                        SET
                            user_given_name = :newName,
                            user_has_given_name = 1
                        WHERE
                            mac_address = :mac ; """

        data = {"mac": device.mac_address, "newName": name}
        self.executeSql(sqlString, data)
        print("Updating device name", device.mac_address, name)


    def _setType(self, device, deviceType):
        if device.device_type == deviceType:
            return

        sqlString = """ UPDATE 
                            device
                        SET
                            device_type = :deviceType,
                            user_identified = :identified
                        WHERE
                            mac_address = :mac ; """

        if deviceType in ["Unknown", "Identifying..."]:
            data = {"deviceType": 'NULL',
                    "mac": device.mac_address, 
                    "identified": 0}

            device.user_identified = 0

        else:
            data = {"mac": device.mac_address,
                    "deviceType": deviceType,
                    "identified": 1}

            device.user_identified = 1
            device.device_type = deviceType

            print("Updating device type", device.mac_address, deviceType)

        self.executeSql(sqlString, data)


    def _setNewIcon(self, device, file):
        mac = device.mac_address

        filename = self.iconDir + 'custom-icons/' + mac + '.png'
        file.save(filename)

        sqlString = """ UPDATE
                            device
                        SET
                            custom_icon = 1
                        WHERE
                            mac_address = :mac; """

        self.executeSql(sqlString, {"mac": device.mac_address})

        device.custom_icon = True
        device.setIcon(self.iconDir)
        print("Updating device icon", device.mac_address, filename)


    def _deleteIcon(self, device, _):
        filename = self.iconDir + "/custom-icons/" + device.mac_address + '.png'
        remove(filename)

        sqlString = """ UPDATE
                            device
                        SET
                            custom_icon = 0
                        WHERE
                            mac_address = :mac ;"""

        self.executeSql(sqlString, {"mac": device.mac_address})
        print("Deleting device icon", device.mac_address, filename)


    def _blockNewDomain(self, device, destinations):
        mac = device.mac_address
        sqlString = """ INSERT OR REPLACE INTO
                            user_block_allow (destination, mac_address, block)
                        VALUES 
                            (:dest, :mac, 1)
                            """
        for dest in destinations.split(','):
            data = {"mac": mac, "dest": dest.strip()}
            self.executeSql(sqlString, data)
            print("Adding new domain to user block list", dest, "for", mac)


    def _setDefaultBlockingPolicy(self, device, cmd):
        block = False if cmd == 'allow' else True
        mac = device.mac_address
        sqlString = """ UPDATE
                            device
                        SET
                            block_default = :block
                        WHERE
                            mac_address = :mac ;"""

        data = {"mac": mac, "block":block}
        self.executeSql(sqlString, data)
        print("Updating default blocking policy to", block, "for", mac)


    def syncBlockList(self, mac):
        args = ["sudo", "bash", "/opt/moniotr/bin/sync-list", mac]
        self.shell.execute(args)
        

    def syncBlockListAll(self):
        for d in self.get():
            self.syncBlockList(d.mac_address)


    def activate(self, mac):
        self.syncBlockList(mac)
        self.devices[mac].activated = True
        sqlString = """ UPDATE
                    device
                SET
                    activated = 1
                WHERE
                    mac_address = :mac ;"""

        self.executeSql(sqlString, {"mac": mac})
        print("Activating device", mac)


    def deactivate(self, mac):
        args = ["sudo", "bash", "/opt/moniotr/bin/dns-override", "wipe", mac]
        self.shell.execute(args)
        self.devices[mac].activated = False
        sqlString = """ UPDATE
                    device
                SET
                    activated = 0
                WHERE
                    mac_address = :mac ;"""
        self.executeSql(sqlString, {"mac": mac})
        print("Deactivating device", mac)


    def allow(self, mac, dest):
        sqlString = """ INSERT OR REPLACE INTO 
                            user_block_allow (mac_address, destination, block)
                        VALUES
                            (:mac, :dest, 0);"""
        data = {"mac": mac, "dest": dest}
        self.executeSql(sqlString, data)
        print("Allowing", dest, "for", mac)


    def block(self, mac, dest):
        sqlString = """ INSERT OR REPLACE INTO  
                            user_block_allow (mac_address, destination, block)
                        VALUES
                            (:mac, :dest, 1);"""
        data = {"mac": mac, "dest": dest}
        self.executeSql(sqlString, data)
        print("Blocking", dest, "for", mac)


class Device(DictObj):

    def __init__(self, dictionary):
        DictObj.__init__(self, dictionary)
        self.locations = []
        self.blockedLocations = []
        self.blockedDestinations = []
        self.queriedDestinations = []
        self.connected = False
        self.configureAttributes()


    def configureAttributes(self):
        if not self.device_type:
            self.device_type = 'Unknown'
        if not self.user_identified:
            if not self.automatically_identified:
                self.device_type = 'Identifying...'
            if self.automatically_identified == 0:
                self.device_type = 'Unknown'
        if not self.vendor:
            if not self.mac_vendor:
                self.vendor = 'Unknown'
            else:
                self.vendor = self.mac_vendor


    def setIcon(self, iconDir):
        self.icon = iconDir
        if self.custom_icon:
            self.icon += 'custom-icons/' + self.mac_address
        else:
            self.icon += 'default-icons/' + self.device_type
        self.icon += '.png'


    def setLocations(self, locations):
        if locations:
            self._normaliseLocations(locations)
            self.locations = locations


    def setBlockedLocations(self, locations):
        if locations:
            self._normaliseLocations(locations)
            self.blockedLocations = locations


    def _normaliseLocations(self, locations, minV=0.1, maxV=0.6):
        # find min and max location counts
        maxL = 0
        minL = inf
        for l in locations:
            if l.count > maxL:
                maxL = l.count
            if l.count < minL:
                minL = l.count

        for l in locations:
            try:
                l.count = (maxV - minV) * \
                    ((l.count - minL) / (maxL - minL)) + minV
            except ZeroDivisionError:
                l.count = (maxV + minV) / 2


    def getLocations(self, blocked=False):
        locations = self.blockedLocations if blocked else self.locations
        data = []
        for l in locations:
            data.append(float(l.latitude))
            data.append(float(l.longitude))
            data.append(l.count)
        return data


    def enumerateBlocked(self):
        return enumerate(self.blockedDestinations)


    def enumerateQueried(self):
        return enumerate(self.queriedDestinations)


if __name__ == "__main__":
    d = Devices(defaultIconDir='tests/', shell=Shell(active=False))
    d.connectDB("tests/moniotr.db.test")
    d.loadDevices()
    assert(len(d.get()) == 4)

    d.loadLocations()
    d.loadDestinations()

    d.loadDeviceMetrics()
    dev = d.devices['20:df:b9:ab:90:42']
    assert(dev.totalDestCount == 1140)
    assert(dev.uniqueDestCount == 30)
    assert(dev.BlockedCount == 5)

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
