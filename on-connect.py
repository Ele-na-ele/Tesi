# run this script as the device connects with dhcp.
# fill the folder /devices/mac with the device's data and start the collection for that device (inform the main process with tcp)
from socket import * 
import sys
import configparser
import os
import re
import time
import random

# read the configuration file
config = configparser.ConfigParser()
config.read("config.ini")

# get the device folder
log_file = config["DHCP"]["LogFile"]
db_file = config["DB"]["DBFile"]

COOLDOWN_TIME = 60

def is_recently_processed(dev_mac,cooldown_time=COOLDOWN_TIME):
    # Check if the hardware address is already in the log and if it's within the cooldown period
    if os.path.exists(log_file):
        with open(log_file, 'r') as f:
            lines = f.readlines()
            for line in lines:
                stored_hw_addr, timestamp = line.strip().split(',')
                # Convert timestamp back to float
                timestamp = float(timestamp)
                # Check if the current time minus the timestamp is less than the cooldown time
                if stored_hw_addr == dev_mac and (time.time() - timestamp) < COOLDOWN_TIME:
                    return True
    return False

def log_processed(dev_mac):
    # Log the hardware address and current timestamp
    with open(log_file, 'a') as f:
        f.write(f"{dev_mac},{time.time()}\n")



# Function to identify the device
def identify_device(dev_mac):
    # perform device identification
    
    # collect traffic for some time and take all info...
    # then choose the type
    device_type_name = "google_pixel_4"
    
    
    return device_type_name
    
# Function to check if the MAC address is valid
def check_mac(dev_mac):
    # Define a regex pattern for a valid MAC address
    mac_pattern = re.compile(r"^([0-9A-Fa-f]{2}:){5}([0-9A-Fa-f]{2})$")
    
    # Check if the MAC address matches the pattern
    if mac_pattern.match(dev_mac):
        return True
    return False

def check_dev_in_db(cursor,dev_mac):
    # check if the device is already in the db
    cursor.execute("SELECT * FROM devices WHERE mac=?", (dev_mac,))
    device = cursor.fetchone()
    
    return device is not None
        
    
def main(dev_mac, dev_ip, dev_name, interface):
    # check if the device is a valid mac address
    if not check_mac(dev_mac):
        return
    
    # immediately check if the device has been processed under the cooldown
    if is_recently_processed(dev_mac):
        # If the device has been recently processed, exit the script
        sys.exit(0)
    
    # log in the recently processed file
    log_processed(dev_mac)
    
    import sqlite3
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    dev_exists = check_dev_in_db(cursor,dev_mac)
    
    # if the device is not in the db, add it
    if not dev_exists:
        # insert the device into the db
        cursor.execute("INSERT INTO devices (mac, interface, ip, dhcp_name, last_dhcp_date) VALUES (?, ?, ?, ?, ?)", (dev_mac, interface, dev_ip, dev_name, time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())))
        conn.commit()
        print(f"Device {dev_mac} added to the database.")
    # if dev is there, update ip, dhcp_name, last_dhcp_date
    else:
        cursor.execute("UPDATE devices SET ip=?, dhcp_name=?, last_dhcp_date=? WHERE mac=?", (dev_ip, dev_name, time.strftime('%Y-%m-%d %H:%M:%S', time.localtime()), dev_mac))
        conn.commit()
        print(f"Device {dev_mac} updated in the database.")
    
    
    # perform device identification (this may take a while)
    dev_type= identify_device(dev_mac)
    
    #update type in the db
    cursor.execute("""
        UPDATE devices 
        SET device_type_name=?, 
            icon_name=COALESCE((SELECT icon_name FROM device_types WHERE name=?), 'other.png') 
        WHERE mac=?
    """, (dev_type, dev_type, dev_mac))

    conn.commit()
    # close the connection
    conn.close()
    
    
if __name__ == "__main__":
    # if the mac is not passed-> Error
    if len(sys.argv) < 5:
        print("Usage: python3 on-connect <device_mac> <device_ip> <device_name> <interface>")
        sys.exit(1)
    # if the ip is not passed, use None
    main(sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4])