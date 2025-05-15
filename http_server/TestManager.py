from DBTests import DBTests
import multiprocessing as mp
import time
import json
from multiprocessing.pool import ThreadPool

from mulini_tests import local_connectivity_test
from mulini_tests import unused_ports_test
from mulini_tests import sample_test
config_file = "/opt/mulini/config.ini"



# THIS FUNCTIONM TAKES THE TEST INFO AND EXECUTES EVERYTHING: first you should set the status to running
#function to execute the tests (step=0 by default means it is a new start, otherwise it means it is a step of an already running test)
def exec_test(test_row,db_file):
    instance_id = test_row["instance_id"]
    #device_id = test_row["device_id"]
    test_type = test_row["test_type"]
    #status = test_row["status"]
    #step_number = test_row["step_number"]
    #input_data = test_row["input_data"]
    
    # update test status to running
    dbt = DBTests()
    dbt.connectDB(db_file)
    
    
    test_row["status"] = "running"
    # set status to running and clear the output data
    # this is important to avoid confusion with the previous steps
    dbt.update_test_info(instance_id=instance_id, status="running",output_data={})
    dbt.disconnectDB()

    # check the test type and execute the corresponding function+
    # after the test concludes it should update the status:
        #   Set the status to (completed, waiting or pending)
        #   Increment the step number
        #   Set the output (if any)
        #   Adjust the input data for the next step (if any) (e.g., the pcap file path or the tshark pid)
    
    if test_type == "local_connectivity":
        local_connectivity_test.exec(test_row)
    elif test_type == "unused_ports":
        unused_ports_test.exec(test_row)
    
    elif test_type == "sample_test":
        sample_test.exec(test_row)
    
    return


# this separate process handles the tests in parallel
class TestManager():
    def __init__(self, db_file, num_workers=2):
        super().__init__()
        self.num_workers = num_workers
        self.db_file = db_file
        self.dbt = DBTests()
        self.reset_scheduled_running()
        self.pool = ThreadPool(processes=num_workers)
        
    def fetch_pending_tests(self):
        # Connect to the database and fetch pending tests in FIFO order
        self.dbt.connectDB(self.db_file)
        pending_tests = self.dbt.get_pending_tests()  # Assuming this method exists
        self.dbt.disconnectDB()
        return pending_tests

    def execute_test(self, test_row):
        # Execute a single test
        exec_test(test_row,self.db_file)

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
        self.dbt.connectDB(self.db_file)
        self.dbt.reset_scheduled_running_tests()
        self.dbt.disconnectDB()
        
        
    def run(self):
        time.sleep(0.5) # Give time for the pool to initialize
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
                self.dbt.update_test_info(test_row["instance_id"], status="scheduled")
                self.dbt.disconnectDB()
                # Execute the test in a separate process
                #self.pool.apply_async(func=self.execute_test, args=(test_row,))
                self.pool.apply_async(self.execute_test, args=(test_row,))
                time.sleep(0.05)
