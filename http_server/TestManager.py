from DBTests import DBTests
import configparser
import multiprocessing as mp
import time
import sample_test
from DBDevices import Devices

config_file = "/home/fabio/Desktop/mulini/mulini-app/config.ini"



config = configparser.ConfigParser()
config.read("/home/fabio/Desktop/mulini/mulini-app/config.ini")
db_file = config["DB"]["DBFile"]

# THIS FUNCTIONM TAKES THE TEST INFO AND EXECUTES EVERYTHING: first you should set the status to running
#function to execute the tests (step=0 by default means it is a new start, otherwise it means it is a step of an already running test)
def exec_test(test_row):
    test_id = test_row["test_id"]
    device_id = test_row["device_id"]
    test_type = test_row["test_type"]
    status = test_row["status"]
    step_number = test_row["step_number"]
    input_data = test_row["input_data"]
    
    # update test status to running
    dbt = DBTests()
    dbt.connectDB(db_file)
    dbt.update_test_info(test_id, status="running")
    dbt.disconnectDB()

    # check the test type and execute the corresponding function+
    # after the test concludes it should update the status:
        #   Set the status to (completed, waiting or pending)
        #   Increment the step number
        #   Set the output (if any)
        #   Adjust the input data for the next step (if any) (e.g., the pcap file path or the tshark pid)
    if test_type == "local_connectivity":
        if step_number == 0:
            pass
        elif step_number == 1:
            pass
            
        # ....
    
    #elif ....
    #elif ....
    
    elif test_type == "sample_test":
        if step_number == 0:
            # start the capture
            sample_test.start_sample_test(test_row)
        elif step_number == 1:
            # stop the capture and save the file
            pass
            
        # ....
    return


# this separate process handles the tests in parallel
class TestManager(mp.Process):
    def __init__(self, num_workers=2):
        super().__init__()
        self.num_workers = num_workers
        self.db_file = db_file
        self.dbt = DBTests()
        self.pool = mp.Pool(processes=num_workers)
        
    def fetch_pending_tests(self):
        # Connect to the database and fetch pending tests in FIFO order
        self.dbt.connectDB(self.db_file)
        pending_tests = self.dbt.get_pending_tests()  # Assuming this method exists
        self.dbt.disconnectDB()
        return pending_tests

    def execute_test(self, test_row):
        # Execute a single test
        exec_test(test_row)

    def set_num_worker(self, num_workers):
        # Update the number of workers in the pool
        self.pool.close()
        self.pool.join()
        
        #reopen the pool
        self.pool = mp.Pool(processes=num_workers)
        
    def get_num_worker(self):
        return self.num_workers
        
    def run(self):
        while True:
            # If the pool is not alive, (maybe you changed num_workers) wait and retry
            if not self.pool._state == mp.pool.RUN:
                time.sleep(0.5)
                continue
            
            # Fetch pending tests from the database            
            pending_tests = self.fetch_pending_tests()

            # If there are no pending tests, wait and retry
            if not pending_tests:
                time.sleep(1)
                continue

            # Execute tests in threads up to the number of workers
            for test_row in pending_tests:
                # Mark the test as 'scheduled' in the database to avoid re-fetching it
                self.dbt.connectDB(self.db_file)
                self.dbt.update_test_info(test_row["test_id"], status="scheduled")
                self.dbt.disconnectDB()
                
                # Execute the test in a separate process
                self.pool.apply_async(self.execute_test, args=(test_row,))
                