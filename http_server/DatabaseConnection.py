import sqlite3
import os


class DatabaseConnection(object):
    def connectDB(self, databaseFile = None):
        if databaseFile is None:
            return None
        self.databaseFile = databaseFile
        self.conn = sqlite3.connect(self.databaseFile)
        self.cur = self.conn.cursor()
        return self

    def disconnectDB(self):
        if self.conn is None:
            return None
        self.cur.close()
        return self
    
    # set the cursor to return rows as dictionaries
    def dictionaryCursor(self, boolean):
        if self.conn is None:
            return None
        self.conn.row_factory = sqlite3.Row if boolean else None
        self.cur = self.conn.cursor()
            
    def executeSql(self, sql, data = None):
        if self.conn is None:
            return None
        if data:
            res = self.cur.execute(sql, data)
        else:
            res = self.cur.execute(sql)
            
        if "UPDATE" or "INSERT" in sql:
            self.conn.commit()
            
        return res
    
    #FOR DEBUG
    def show_db(self):
        if self.conn is None:
            return None
        self.cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = self.cur.fetchall()
        for table in tables:
            print(f"Table: {table[0]}")
            self.cur.execute(f"SELECT * FROM {table[0]};")
            rows = self.cur.fetchall()
            for row in rows:
                print(row)
        return self
    
    def show_table(self, table):
        if self.conn is None:
            return None
        self.cur.execute(f"SELECT * FROM {table};")
        rows = self.cur.fetchall()
        for row in rows:
            print(row)
        return self

if __name__ == "__main__":
    config_file = "/opt/mulini/config.ini"
    import configparser
    
    #parse config file
    config = configparser.ConfigParser()
    config.read(config_file)
    try:
        basic_folder = config['GENERAL']['BasicFolder']
    except KeyError:
        basic_folder = os.path.dirname(os.path.abspath(__file__))
        
    db_file = basic_folder + "/" + config['DB']['DBFile']
    
    dbconn = DatabaseConnection()
    dbconn.connectDB(db_file)
    dbconn.show_db()
    dbconn.show_table("devices")
    
    dbconn.disconnectDB()
    