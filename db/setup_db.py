import sqlite3
import configparser

config = configparser.ConfigParser()
config.read('/home/fabio/Desktop/mulini/mulini-app/config.ini')
db_file = config['DB']['DBFile']

# Connect to SQLite database (creates it if it doesn't exist)
conn = sqlite3.connect('mydatabase.db')
cursor = conn.cursor()

# table definitions in JSON format
table_definitions = {
    "devices": [ 
        "id INTEGER PRIMARY KEY AUTOINCREMENT",
        "name TEXT",
        "brand TEXT",
        "device_type TEXT",
        "mac TEXT UNIQUE NOT NULL",
        "ip TEXT",
        "dhcp_name TEXT",
        "last_dhcp_date DATE",
        "FOREIGN KEY (device_type) REFERENCES device_types(name)",
    ],
    "device_types": [
        "id INTEGER PRIMARY KEY AUTOINCREMENT",
        "name TEXT UNIQUE NOT NULL",
        "full_name TEXT",
        "category TEXT",
        "image_path TEXT"
    ],

    "test_types": [
        "id INTEGER PRIMARY KEY AUTOINCREMENT",
        "name TEXT UNIQUE NOT NULL",
        "description TEXT"
    ],
    
    "instanced_tests": [
        "id INTEGER PRIMARY KEY AUTOINCREMENT",
        "device_id INTEGER NOT NULL",
        "test_type TEXT NOT NULL",
        "start_time DATE",
        "end_time DATE",
        "status TEXT CHECK(status IN ('pending', 'active', 'complete'))",
        "step_number INTEGER",
        "result TEXT",
        "FOREIGN KEY (device_id) REFERENCES devices(id)",
        "FOREIGN KEY (test_type) REFERENCES test_types(name)"
    ],
}

csv_folder = "/home/fabio/Desktop/mulini/mulini-app/defaults"

# create tables
for table_name, columns in table_definitions.items():
    columns_sql = ", ".join(columns)
    create_stmt = f"CREATE TABLE IF NOT EXISTS {table_name} ({columns_sql})"
    print(f"Executing query for table: {table_name}")
    cursor.execute(create_stmt)

    
    csv_file = csv_folder + f"/{table_name}.csv"
    with open(csv_file, "r") as f:
        next(f)  # Skip the first line if it's a header
        lines = f.readlines()
        for line in lines:
            values = line.strip().split(",")
            values = [v if v != "NULL" else None for v in values]
            values = tuple(values)
            insert_stmt = f"INSERT INTO {table_name} VALUES {values}"
            print(f"Executing query for table: {table_name}")
            cursor.execute(insert_stmt)


# Commit changes and close connection
conn.commit()
conn.close()
print("Tables created successfully.")
