#!/usr/bin/python3

# run this script as the device connects with dhcp.
# fill the folder /devices/mac with the device's data and start the collection for that device (inform the main process with tcp)
from socket import * 
import sys
import configparser
import os
import re
import time
import subprocess

# read the configuration file
config = configparser.ConfigParser()
config.read("/opt/mulini/config.ini")

# get the device folder
try:
    basic_folder = config['GENERAL']['BasicFolder']
except:
    sys.exit("Error: BasicFolder not found in config.ini")
    

db_file = basic_folder + "/" + config['DB']['DBFile']
log_file = basic_folder + "/logs/" + config['DHCP']['LogFile']

COOLDOWN_TIME = 60

def is_recently_processed(dev_mac,cooldown_time=COOLDOWN_TIME):
    # Check if the hardware address is already in the log and if it's within the cooldown period
    if os.path.exists(log_file):
        with open(log_file, 'r') as f:
            lines = f.readlines()
            for line in lines:
                try:
                    stored_hw_addr, timestamp = line.strip().split(',')
                    # Convert timestamp back to float
                    timestamp = float(timestamp)
                    # Check if the current time minus the timestamp is less than the cooldown time
                    if stored_hw_addr == dev_mac and (time.time() - timestamp) < COOLDOWN_TIME:
                        return True
                except:
                    continue
    return False

def log_processed(dev_mac):
    # Log the hardware address and current timestamp
    with open(log_file, 'a') as f:
        f.write(f"{dev_mac},{time.time()}\n")

def get_mac_vendor(dev_mac):
    import requests
    dev_mac_modified = ":".join(dev_mac.split(":")[:3]) + ":AA:AA:AA"
    response = requests.get(f"https://api.macvendors.com/{dev_mac_modified}")
    if response.status_code == 200:
        return response.text
    else:
        return "Unknown Vendor"
    

# Function to identify the device
def identify_device(dev_mac):
    default_type = "generic_smartphone"
    hardcoded_devices = {
        "ec:75:0c:53:a8:f4": "tapo_l900",
        "ec:75:0c:53:a8:f3": "tapo_l900",
        "90:9a:4a:61:a2:6e": "tapo_c100",
        "2a:a9:0e:29:a1:a8": "google_pixel3",
        "54:f1:5f:14:13:23": "ezviz_c6n",
        "14:c1:4e:a2:f6:39":"google_home_mini",
        "fc:2a:46:98:3b:b5":"realme_12_pro_plus"
        
        # Add more hardcoded devices as needed
    }
    
    # perform device identification
    time.sleep(10)
    
    # collect traffic for some time and take all info...
    # then choose the type
    if dev_mac in hardcoded_devices:
        return hardcoded_devices[dev_mac]
    
    return default_type
    
# Function to check if the MAC address is valid
def check_mac(dev_mac):
    # Define a regex pattern for a valid MAC address
    mac_pattern = re.compile(r"^([0-9A-Fa-f]{2}:){5}([0-9A-Fa-f]{2})$")
    
    # Check if the MAC address matches the pattern
    if mac_pattern.match(dev_mac):
        return True
    return False

def get_interfaces():
    result = subprocess.run(['ifconfig', '-a'], capture_output=True, text=True)
    interfaces = []
    for line in result.stdout.splitlines():
        if line and not line[0].isspace():
            # The interface name is the first token before a space or colon
            iface = line.split()[0].split(':')[0]
            interfaces.append(iface)
    return interfaces

def get_device_interface(dev_mac):
    # Get the list of interfaces
    interfaces = get_interfaces()
    
    # Check each interface for the device MAC address
    for iface in interfaces:
        try:
            # Use the 'iw' command to check connected devices on the interface
            cmd = f"iw dev {iface} station dump | grep Station | awk '{{print $2}}'"
            output = subprocess.check_output(cmd, shell=True, text=True)
            connected_macs = output.splitlines()
            
            if dev_mac in connected_macs:
                return iface
        except subprocess.CalledProcessError:
            continue  # If the command fails, skip to the next interface
    
    return "unknown_interface"

# Function to check if the device is already in the database
def check_dev_in_db(cursor, dev_mac):
    # check if the device is already in the db
    # returns a tuple (a,b) where a is True if the device is in the db, b is True if the device is not an unknown device
    cursor.execute("SELECT dev_type FROM devices WHERE mac=?", (dev_mac,))
    device = cursor.fetchone()
    
    if device is None:
        return (False, False)
    
    return (True, device[0] != "unknown_device")

# Function to adjust the MAC address format
def fix_mac(dev_mac):
    # Ensure each byte in the MAC address has two characters
    dev_mac = dev_mac.lower()
    dev_mac = ":".join(byte.zfill(2) for byte in dev_mac.split(":"))
    return dev_mac


def main(dev_mac, dev_ip, dev_name,interface=None):
    print("Called script for device: ",dev_mac)    
    dev_mac = fix_mac(dev_mac)
    

    # check if the device is a valid mac address
    if not check_mac(dev_mac):
        print("Invalid MAC address format. Exiting...")
        return
    

    # immediately check if the device has been processed under the cooldown
    if is_recently_processed(dev_mac):
        print("Device has been processed recently, exiting...")
        # If the device has been recently processed, exit the script
        sys.exit(0)
    
    # log in the recently processed file
    print("Logging device...")
    log_processed(dev_mac)
    
    # assign device interface
    if interface is None:
        interface =get_device_interface(dev_mac)
        print("Device interface: ",interface)
    
    #check if the device is already in the db
    import sqlite3
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    dev_exists, prev_identified = check_dev_in_db(cursor,dev_mac)
    
    # if the device is not in the db, add it
    if not dev_exists:
        print("Device not in the db, adding it...")
        # get the mac vendor
        mac_vendor = get_mac_vendor(dev_mac)
        dev_type = "loading_device"
        # insert the device into the db
        cursor.execute("INSERT INTO devices (mac, name, interface, dev_type, ip, dhcp_name, last_dhcp_date, mac_vendor) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (dev_mac, dev_name, interface, dev_type, dev_ip, dev_name, time.strftime('%Y-%m-%d %H:%M:%S', time.localtime()), mac_vendor))
        conn.commit()
        print(f"Device {dev_mac} added to the database.")
        
    # if dev is there, update ip, dhcp_name, last_dhcp_date
    else:
        cursor.execute("UPDATE devices SET interface=?, ip=?, dhcp_name=?, last_dhcp_date=? WHERE mac=?", (interface, dev_ip, dev_name, time.strftime('%Y-%m-%d %H:%M:%S', time.localtime()), dev_mac))
        conn.commit()
        print(f"Device {dev_mac} updated in the database.")
    
    
    if not prev_identified:    
        # perform device identification (this may take a while)
        dev_type= identify_device(dev_mac)
        
        #check if dev_type is in the db
        cursor.execute("SELECT dev_type_id FROM device_types WHERE dev_type_id=?", (dev_type,))
        dev_type_exists = cursor.fetchone()
        if not dev_type_exists:
            dev_type = "unknown_device"
        
        # Generate a unique device name based on the device type and count of devices with the same type
        cursor.execute("""
            SELECT dt.type_name, COUNT(d.mac) 
            FROM device_types dt 
            LEFT JOIN devices d ON dt.dev_type_id = d.dev_type 
            WHERE dt.dev_type_id = ?
        """, (dev_type,))
        dev_type_name, count = cursor.fetchone()
        dev_name = f"{dev_type_name} ({count + 1})"
        print("device name: ",dev_name)
        
        #update type in the db
        cursor.execute("""
            UPDATE devices 
            SET dev_type=?,
            name=?
            WHERE mac=?
        """, (dev_type, dev_name,dev_mac))

    conn.commit()
    # close the connection
    conn.close()
    
    
if __name__ == "__main__":
    # if the mac is not passed-> Error
    if len(sys.argv) < 4:
        print("Usage: python3 on-connect.py <device_mac> <device_ip> <device_name> [interface]")
        sys.exit(1)
    try:
        interface = sys.argv[4]
    except IndexError:
        interface = None
    # if the ip is not passed, use None
    main(sys.argv[1],sys.argv[2],sys.argv[3],interface=interface)
