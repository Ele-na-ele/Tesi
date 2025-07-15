from DBRegulations import DBRegulations
import multiprocessing as mp
import time
from multiprocessing.pool import ThreadPool


class LLMRegulationsManager():
    def __init__(self, db_file, num_workers=1):
        super().__init__()
        self.num_workers = num_workers
        self.db_file = db_file
        self.dbr = DBRegulations()
        self.pool = ThreadPool(processes=num_workers)
        self.reset_scheduled_running()
        
    def fetch_pending_regulations(self):
        try:
            self.dbr.connectDB(self.db_file)
            pending_regulations = self.dbr.get_pending_regulations()
            self.dbr.disconnectDB()
        except:
            pending_regulations = []
            
        print("Pending regulations fetched: ", len(pending_regulations))
        return pending_regulations

    def execute_regulation(self, regulation_row):
        print("Executing regulation: ", regulation_row["regulation_id"])
        try:
            self.dbr.connectDB(self.db_file)
            self.dbr.update_regulation_info(regulation_row["regulation_id"], custom_status="running")
            self.dbr.disconnectDB()
            print("Regulation status updated to 'running'")
        except Exception as e:
            print("ERROR updating regulation status: ", e)
            return
        a = 0
        while True: # for i in range(20): 
            a = a + 1
            time.sleep(1)
        print("Regulation finished: ", regulation_row["regulation_id"])
        
        try:
            self.dbr.connectDB(self.db_file)
            self.dbr.update_regulation_info(regulation_row["regulation_id"], description="This is a custom regulation using LLM", custom_status="complete")
            self.dbr.disconnectDB()
        except Exception as e:
            print("ERROR updating regulation status: ", e)
            return

    def set_num_workers(self, num_workers):
        print("Changing number of workers to: ",num_workers)
        # Update the number of workers in the pool
        self.pool.close()
        self.pool.join()
        #reopen the pool
        self.pool = ThreadPool(processes=num_workers)
        self.num_workers = num_workers
        
    def get_num_workers(self):
        return self.num_workers
        
    def reset_scheduled_running(self):
        try:
            self.dbr.connectDB(self.db_file)
            self.dbr.reset_scheduled_running_regulations()
            self.dbr.disconnectDB()
        except Exception as e:
            print("ERROR resetting scheduled running regulations: ", e)
        
    def run(self):
        time.sleep(0.5) # Give time for the pool to initialize
        
        while True:
            # If the pool is not alive, (maybe you changed num_workers) wait and retry
            if not self.pool._state == mp.pool.RUN:
                time.sleep(0.5)
                continue
            
            # Fetch pending tests from the database            
            pending_regulations = self.fetch_pending_regulations()

            # If there are no pending tests, wait and retry
            if not pending_regulations:
                time.sleep(1)
                continue

            for regulation_row in pending_regulations:
                print("Pending_reg:", len(pending_regulations))
                # Mark the regulation as 'scheduled' in the database to avoid re-fetching it
                try:
                    self.dbr.connectDB(self.db_file)
                    self.dbr.update_regulation_info(regulation_row["regulation_id"], custom_status="scheduled")
                    print("Regulation marked as scheduled: ", regulation_row["regulation_id"])
                    self.dbr.disconnectDB()
                except Exception as e:
                    print("ERROR: ",e)
                    continue
                self.pool.apply_async(self.execute_regulation, args=(regulation_row,))
                time.sleep(0.1) # small delay between regulations

            time.sleep(0.5)  # Small delay to avoid busy waiting