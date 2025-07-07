import sqlite3
import configparser
import os
import pwd
import grp
import pandas as pd
#check for sudo permissions or return
if os.geteuid() != 0:
    print("WARNING: This script must be run with root privileges.")
    exit(1)


#parse config file
config = configparser.ConfigParser()
config.read("/opt/mulini/config.ini")
try:
    basic_folder = config['GENERAL']['BasicFolder']
except KeyError:
    basic_folder = os.path.dirname(os.path.abspath(__file__))
    
db_file = basic_folder + "/" + config['DB']['DBFile']
data_dir = basic_folder + "/data"


defaults_folder = basic_folder + "/defaults"

# Remove the database file if it already exists
if os.path.exists(db_file):
    os.remove(db_file)
    print(f"Existing database file '{db_file}' removed.")
print("Database file path:", db_file)

# Connect to SQLite database (creates it if it doesn't exist)
#conn = sqlite3.connect('mydatabase.db')
conn = sqlite3.connect(db_file)
cursor = conn.cursor()

# table definitions in JSON format
table_definitions = {
    "devices": [ 
        "dev_id INTEGER PRIMARY KEY AUTOINCREMENT",
        "mac TEXT UNIQUE NOT NULL",
        "name TEXT",
        "custom_name TEXT",
        "interface TEXT NOT NULL",
        "dev_type TEXT DEFAULT 'unknown_device'",
        "ip TEXT",
        "dhcp_name TEXT",
        "last_dhcp_date DATE",
        "custom_icon_path TEXT",
        "mac_vendor TEXT",
        "active INTEGER DEFAULT 1",
        "FOREIGN KEY (dev_type) REFERENCES device_types(dev_type_id)"
    ],
    "device_types": [
        "dev_type_id TEXT PRIMARY KEY NOT NULL",
        "type_name TEXT",
        "vendor TEXT",
        "category TEXT",
        "icon_name TEXT"
    ],

    "test_types": [
        "test_type_id TEXT PRIMARY KEY NOT NULL",
        "type_name TEXT",
        "num_steps INTEGER DEFAULT 1",
        "description TEXT"
    ],
    
    "instanced_tests": [
        "instance_id INTEGER PRIMARY KEY AUTOINCREMENT",
        "device_id INTEGER NOT NULL",
        "test_type TEXT NOT NULL",
        "start_time DATE",
        "end_time DATE",
        "status TEXT CHECK(status IN ('pending', 'running', 'complete','waiting','scheduled', 'failed'))",
        "step_number INTEGER",
        "input_data TEXT DEFAULT '{}'",
        "output_data TEXT DEFAULT '{}'",
        "FOREIGN KEY (device_id) REFERENCES devices(dev_id)",
        "FOREIGN KEY (test_type) REFERENCES test_types(test_type_id)"
    ],
    
    "available_tests": [
        "id INTEGER PRIMARY KEY AUTOINCREMENT",
        "test_type TEXT NOT NULL",
        "dev_type TEXT",
        "dev_category TEXT",
        "allowed INTEGER DEFAULT 1",
        "FOREIGN KEY (dev_category) REFERENCES device_types(category)",
        "FOREIGN KEY (dev_type) REFERENCES device_types(dev_type_id)",
        "FOREIGN KEY (test_type) REFERENCES test_types(test_type_id)"
    ],
    
    "regulations": [
        "regulation_id INTEGER PRIMARY KEY AUTOINCREMENT",
        "name TEXT NOT NULL",
        "full_name TEXT",
        "description TEXT",
        "full_description TEXT",
        "url TEXT NOT NULL",
        "file_name TEXT NOT NULL",
        "enabled INTEGER DEFAULT 0",
        "is_default INTEGER DEFAULT 1",
        "custom_status TEXT CHECK(custom_status IN ('','pending', 'running', 'complete','scheduled', 'failed'))",
        "custom_message TEXT DEFAULT ''"
    ],
    
    "regulations_tests": [
        "id INTEGER PRIMARY KEY AUTOINCREMENT",
        "regulation_id TEXT NOT NULL",
        "test_type TEXT NOT NULL",
        "FOREIGN KEY (regulation_id) REFERENCES regulations(regulation_id)",
        "FOREIGN KEY (test_type) REFERENCES test_types(test_type_id)"
    ],
    "regulation_compatibility": [
        "id INTEGER PRIMARY KEY AUTOINCREMENT",
        "regulation_id TEXT NOT NULL",
        "dev_type TEXT",
        "dev_category TEXT",
        "compatible INTEGER DEFAULT 1",
        "FOREIGN KEY (dev_category) REFERENCES device_types(category)",
        "FOREIGN KEY (dev_type) REFERENCES device_types(dev_type_id)",
        "FOREIGN KEY (regulation_id) REFERENCES regulations(regulation_id)"
    ],
}

#csv_folder = "/home/deangelis/Desktop/MULINI/github/mulini-app/defaults"

# create tables
for table_name, columns in table_definitions.items():
    columns_sql = ", ".join(columns)
    create_stmt = f"CREATE TABLE IF NOT EXISTS {table_name} ({columns_sql})"
    print(f"Executing query for table: {table_name}")
    cursor.execute(create_stmt)

    
    csv_filename = defaults_folder + f"/{table_name}.csv"
    """
    with open(csv_filename, "r") as f:
        next(f)  # Skip the first line if it's a header
        lines = f.readlines()
        for line in lines:
            values = line.strip().split(",")
            values = [v if v != "NULL" else None for v in values]
            values = tuple(values)
            insert_stmt = f"INSERT INTO {table_name} VALUES {values}"
            print(f"Executing: {insert_stmt}")
            #cursor.execute(insert_stmt)
    """
    #read csv
    df = pd.read_csv(csv_filename, header=0, quotechar='"')
    for index, row in df.iterrows():
        values = tuple("" if pd.isna(v) or v is None else str(v) for v in row)
        insert_stmt = f"INSERT INTO {table_name}{tuple(df.columns)} VALUES {values}"
        print(f"Executing: {insert_stmt}")
        cursor.execute(insert_stmt)

# Commit changes and close connection
conn.commit()
conn.close()

#get current user name
user = os.environ.get("SUDO_USER") or os.environ.get("USER") or os.getlogin()
uid = pwd.getpwnam(user).pw_uid
gid = grp.getgrnam("dhcpd").gr_gid
os.chown(db_file, uid, gid)  # Change ownership to user 'fabio' and group 'dhcp'

os.chmod(db_file, 0o777)
print("Tables created successfully.")
