import configparser
import os
import json
import time
import statistics
import datetime
import traceback
import subprocess
import re

from DBDevices import DBDevices
from DBTests import DBTests

# --- Configuration ---
config_file = "/opt/mulini/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
try:
    basic_folder = config['GENERAL']['BasicFolder']
except KeyError:
    basic_folder = os.path.dirname(os.path.abspath(__file__))

db_file = basic_folder + "/" + config['DB']['DBFile']
data_dir = basic_folder + "/data"

# Time Durations (in seconds)
INITIAL_PING_COUNT = 30
PING_INTERVAL = 1
PING_TIMEOUT = 1
SYN_FLOOD_DURATION = 30
IDLE_DURATION = 15
TEST_RETRIES = 5

# Recovery and Flood Configuration
RECOVERY_FACTOR = 3

# Global flood port storage
flood_port = []

def fast_nmap_scan(ip):
    print(f"[INFO] Scanning {ip} for open TCP ports with nmap...")
    try:
        result = subprocess.run(
            ["sudo", "nmap", "-sS", "--stats-every", "10s", ip],
            capture_output=True, text=True, check=True
        )
        ports = []
        for line in result.stdout.splitlines():
            match = re.match(r'^(\d+)/tcp\s+open', line)
            if match:
                ports.append(int(match.group(1)))
        return ports
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] Nmap scan failed: {e}")
        return []

def ping(target, count, interval=PING_INTERVAL, timeout=PING_TIMEOUT):
    rtts = []
    for _ in range(count):
        start = time.time()
        proc = subprocess.run(
            ["ping", "-c", "1", "-W", str(timeout), target],
            capture_output=True
        )
        elapsed = (time.time() - start) * 1000
        rtts.append(elapsed if proc.returncode == 0 else None)
        time.sleep(interval)
    return rtts

def syn_flood(target, port, duration=SYN_FLOOD_DURATION):
    cmd = ["sudo", "hping3", "--flood", "--syn", "-p", str(port), target]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(duration)
    except Exception as e:
        print(f"[ERROR] Exception during SYN flood: {e}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

def scan_ports(test_info):
    """
    Step 1: discover an open port via fast_nmap_scan and update DB.
    """
    print("Step 1 of Recovery Test: Started")
    dbt = None
    try:
        dbt = DBTests()
        dbt.connectDB(db_file)

        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]

        dbt.update_test_info(
            instance_id=instance_id,
            status="running",
            start_time=str(datetime.datetime.now())
        )

        # Retrieve device IP
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        device_ip = dbd.get_device_info(device_id=dev_id)["ip"]
        dbd.disconnectDB()

        # Scan ports
        open_ports = fast_nmap_scan(device_ip)
        next_step = step_number + 1

        if not open_ports:
            # No ports → finish immediately
            test_result = {
                "test_result": "yes",
                "recovery_time": "0 seconds"
            }
            dbt.update_test_info(
                instance_id=instance_id,
                status="complete",
                step_number=next_step,
                input_data={},
                output_data={"res": test_result},
                end_time=str(datetime.datetime.now().replace(microsecond=0))
            )
        else:
            global flood_port
            flood_port = [open_ports[0]]
            print(f"[INFO] Flood port discovered: {flood_port[0]}")
            dbt.update_test_info(
                instance_id=instance_id,
                status="pending",
                step_number=next_step,
                input_data={},
                output_data={
                    "return_code": "success",
                    "step_number": next_step,
                    "step_results": {},
                    "output_for_user": {}
                }
            )

    except Exception:
        if dbt:
            dbt.update_test_info(
                instance_id=instance_id,
                status="failed",
                step_number=step_number,
                input_data={},
                output_data={},
                end_time=str(datetime.datetime.now().replace(microsecond=0))
            )
        print("Generic error in Step 1 of Recovery Test:")
        traceback.print_exc()
    finally:
        if dbt:
            dbt.disconnectDB()
        print("Step 1 of Recovery Test: Finished")

def recovery_test(test_info):
    """
    Step 2: perform SYN flood, then ping retries to measure recovery.
    """
    print("Step 2 of Recovery Test: Started")
    dbt = None
    try:
        dbt = DBTests()
        dbt.connectDB(db_file)

        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]

        dbt.update_test_info(instance_id=instance_id, status="running")

        # Retrieve device IP
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        device_ip = dbd.get_device_info(device_id=dev_id)["ip"]
        dbd.disconnectDB()

        # Measure baseline RTT threshold
        start_time = time.time()
        baseline_rtts = [r for r in ping(device_ip, INITIAL_PING_COUNT) if r is not None]
        threshold = statistics.mean(baseline_rtts) if baseline_rtts else None

        # SYN flood and idle
        if flood_port:
            syn_flood(device_ip, flood_port[0])
        else:
            print("[ERROR] No flood port available for SYN flood.")
        time.sleep(IDLE_DURATION)

        # Retry ping sessions
        recovered = False
        for session in range(1, TEST_RETRIES + 1):
            rtts = [r for r in ping(device_ip, INITIAL_PING_COUNT) if r is not None]
            if rtts and threshold and statistics.mean(rtts) <= threshold * RECOVERY_FACTOR:
                recovered = True
                break
            time.sleep(IDLE_DURATION)

        # Build result
        if recovered:
            recovery_time = IDLE_DURATION + (session - 1) * (IDLE_DURATION + INITIAL_PING_COUNT * PING_INTERVAL)
            test_result = {"test_result": "yes", "recovery_time": f"{recovery_time} seconds"}
            print(f"test_result: {test_result}")
        else:
            test_result = {"test_result": "no"}

        # Finalize in DB
        next_step = step_number + 1
        dbt.update_test_info(
            instance_id=instance_id,
            status="complete",
            step_number=next_step,
            input_data={},
            output_data={"res": test_result},
            end_time=str(datetime.datetime.now().replace(microsecond=0))
        )

    except Exception:
        if dbt:
            dbt.update_test_info(
                instance_id=instance_id,
                status="failed",
                step_number=step_number,
                input_data={},
                output_data={},
                end_time=str(datetime.datetime.now().replace(microsecond=0))
            )
        print("Generic error in Step 2 of Recovery Test:")
        traceback.print_exc()
    finally:
        if dbt:
            dbt.disconnectDB()
        print("Step 2 of Recovery Test: Finished")

def exec(test_info):
    step = test_info.get("step_number", 0)
    if step == 0:
        scan_ports(test_info)
    elif step == 1:
        recovery_test(test_info)
