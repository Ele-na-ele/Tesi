import re
import psutil
import socket
import subprocess

def get_wan_interface_iproute():
    try:
        output = subprocess.check_output(['ip', 'route', 'show', 'default'], text=True)
        # Example output: "default via 192.168.1.1 dev eth0 proto dhcp metric 100"
        for line in output.strip().splitlines():
            parts = line.split()
            if 'dev' in parts:
                dev_index = parts.index('dev')
                return parts[dev_index + 1]
    except subprocess.CalledProcessError:
        return None

def get_mac_address(interface_name):
    """
    Get the MAC address of a network interface.
    :param interface_name: Name of the network interface (e.g., 'eth0', 'wlan0').
    :return: MAC address as a string, or None if not found.
    """
    try:
        with open(f'/sys/class/net/{interface_name}/address') as f:
            mac = f.read().strip()
        return mac
    except FileNotFoundError:
        return None

def get_ip_address(ifname):
    print(ifname)
    addrs = psutil.net_if_addrs()
    if ifname in addrs:
        for addr in addrs[ifname]:
            print(addr)
            if addr.family == socket.AF_INET:
                return addr.address
    return None
    
class DictObj():
    
    def __init__(self, dictionary=None):
        if dictionary:
            for key, val in dict(dictionary).items():
                setattr(self, key, val)
    
    def __getitem__(self, key):
        return getattr(self, key)
    
    
    def __setitem__(self, key, val):
        setattr(self, key, val)

        
    def __str__(self):
        return str(vars(self))
    
    
if __name__ == "__main__":
    assert(isIpV4("test") == False)
    assert(isIpV4("8.8.8.8") == True)
    assert(isIpV4("FE80::0202:B3FF:FE1E:8329") == False)
    
    assert(isValidPassphrase("test") == False)
    assert(isValidPassphrase("testtest") == True)
    assert(isValidPassphrase("tes t") == False)
    assert(isValidPassphrase("ttttttttttttttttttttttttttttttttt") == False)
    
    assert(isValidSsid("t") == False)
    assert(isValidSsid("test") == True)
    assert(isValidSsid("ttttttttttttttttttttttttttttttttt") == False)
    
    dictionary = {"A":"a", "B":"b"}
    d = DictObj(dictionary)
    assert(d.A == "a")
    assert(d["A"] == "a")
    d.A = "b"
    assert(d.A == "b")
    assert(d["A"] == "b")
    d.B = "a"
    assert(d.B == "a")
    assert(d["B"] == "a")
    assert(str(d) == "{'A': 'b', 'B': 'a'}")

    assert(isValidHexCode('#e30073') == True)
    assert(isValidHexCode('#e300735') == False)
    assert(isValidHexCode('e30073') == False)

