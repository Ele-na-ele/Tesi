import configparser
import json
import os
import subprocess
import traceback
import shutil  # Import necessario per sovrascrivere il file originale
import datetime
import re
from presidio_analyzer import AnalyzerEngine
import psutil
import pyshark
from utils import get_wan_interface_iproute
from DBDevices import DBDevices
from DBTests import DBTests
import time

config_file = "/opt/mulini/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
try:
    basic_folder = config['GENERAL']['BasicFolder']
except KeyError:
    basic_folder = os.path.dirname(os.path.abspath(__file__))
    
db_file = basic_folder + "/" + config['DB']['DBFile']
data_dir = basic_folder + "/data"

def find_printable_runs(raw_bytes, min_len=8):
    """
    Identify continuous runs of printable ASCII bytes in a byte sequence.

    Args:
        raw_bytes (bytes): The raw byte sequence to scan.
        min_len (int): Minimum length of printable run to keep.

    Returns:
        List[Tuple[int, str]]: A list of tuples (offset, decoded_str) for each valid run.
    """
    # Define printable ASCII byte range
    printable = set(range(0x20, 0x7F))
    results = []  # Collected runs
    start = None  # Start index of current run

    for i, b in enumerate(raw_bytes):
        if b in printable:
            # Begin a new run if not already started
            if start is None:
                start = i
        else:
            # End of a run: if sufficiently long, decode and append
            if start is not None and (i - start) >= min_len:
                snippet = raw_bytes[start:i].decode('ascii', errors='ignore')
                results.append((start, snippet))
            start = None

    # Handle run that reaches end of buffer
    if start is not None and (len(raw_bytes) - start) >= min_len:
        snippet = raw_bytes[start:].decode('ascii', errors='ignore')
        results.append((start, snippet))

    return results

def merge_snippets(snippets, merge_distance=20):
    """
    Merge adjacent/close snippets within merge_distance bytes.
    """
    if not snippets:
        return []
    merged = []
    current_offset, current_text = snippets[0]
    for offset, text in snippets[1:]:
        if offset <= current_offset + len(current_text) + merge_distance:
            current_text += text
        else:
            merged.append((current_offset, current_text))
            current_offset, current_text = offset, text
    merged.append((current_offset, current_text))
    return merged

########TO CHECK FOR INTEGRATION######
###The MAC address of the phone is static in the configuration file
###The device information are statically stored in the database

def is_tshark_process(pid):
    try:
        result = subprocess.run(
            ["ps", "-p", str(pid), "-o", "comm="],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        process_name = result.stdout.strip()
        return process_name == "tshark"
    except Exception as e:
        print(f"Error: {e}")
        return False


import subprocess

def extract_payloads_from_pcap(pcap_path: str) -> list[str]:
    """
    Extract unique printable payloads from a single PCAP file.

    This function:
      1. Applies a display filter to exclude TCP retransmissions and unwanted protocols.
      2. Extracts raw hex from data, TCP payload, and UDP payload fields.
      3. Decodes each hex string to bytes and finds printable-ASCII runs.
      4. Returns a list of unique text payloads.

    Args:
        pcap_path (str): Path to the input .pcap or .pcapng file.

    Returns:
        List[str]: Unique printable payload strings.
    """
    MIN_RUN_LENGTH = 8

    # Protocols to exclude at display time (TCP retransmissions + these protocols)
    excluded = [
        "tcp.analysis.retransmission",
        "tcp.analysis.fast_retransmission",
        "dns", "tls", "bootp",
        "mdns", "llmnr", "lldp", "ssdp",
        "ospf", "eigrp", "bgp"
    ]
    # build display filter: not each excluded protocol
    display_filter = " and ".join(f"not {proto}" for proto in excluded)

    # Fields to extract as raw hex
    fields = ["data", "tcp.payload", "udp.payload"]

    all_hex_payloads = []
    base_cmd = [
        "tshark", "-r", pcap_path,
        "-T", "fields",
        "-Y", display_filter
    ]

    # extract each field separately
    for field in fields:
        cmd = base_cmd + ["-e", field, "-Y", f"{display_filter} and {field}"]
        try:
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                check=True
            )
        except subprocess.CalledProcessError:
            continue

        for line in result.stdout.splitlines():
            line = line.strip()
            if line:
                all_hex_payloads.append(line)

    # decode and extract printable runs
    unique_texts = []
    seen = set()

    for hex_str in all_hex_payloads:
        try:
            raw_bytes = bytes.fromhex(hex_str.replace(":", "").replace(" ", ""))
        except ValueError:
            continue

        runs = find_printable_runs(raw_bytes, min_len=MIN_RUN_LENGTH)
        merged = merge_snippets(runs)

        for _, text in merged:
            clean = text.strip()
            if clean and clean not in seen:
                seen.add(clean)
                unique_texts.append(clean)

    return unique_texts

def extract_pii_and_mac(payloads):
    """
    Analyze a list of text payloads for PII entities and MAC addresses.

    Args:
        payloads (List[str]): Extracted text snippets from network traffic.

    Returns:
        List[dict]: Findings with keys entity_type, text, score.
    """
    analyzer = AnalyzerEngine()  # Presidio PII analyzer instance

    # Regex to match common MAC address formats
    mac_regex = re.compile(
        r'(?i)\b(?:[0-9A-F]{2}([-:]))(?:[0-9A-F]{2}\1){4}[0-9A-F]{2}\b'
        r'|\b(?:[0-9A-F]{4}\.){2}[0-9A-F]{4}\b'
    )

    global_texts = set()  # Deduplication across both PII and MAC
    findings = []         # Collected findings

    for text in payloads:  # Removed tqdm
        # Analyze for PII entities
        results = analyzer.analyze(text=text, language="en")
        filtered = [
            (r.entity_type, text[r.start:r.end], r.score)
            for r in results
            if r.score >= 0.60 and (r.end - r.start) >= 5
        ]

        for etype, snippet, score in filtered:
            # Skip URLs that have no query parameters
            if etype == "URL" and "?" not in snippet:
                continue
            if snippet not in global_texts:
                global_texts.add(snippet)
                findings.append({
                    "entity_type": etype,
                    "text": snippet,
                    "score": round(score, 2)
                })

        # Identify MAC addresses via regex
        for m in mac_regex.finditer(text):
            mac = m.group()
            if mac not in global_texts:
                global_texts.add(mac)
                findings.append({
                    "entity_type": "MAC_ADDRESS",
                    "text": mac,
                    "score": 1.00
                })

    return findings




def analyze_pcap(pcap_file):
    """
    Analyzes the captured pcap file for personal information and attempts to repair it if corrupted.
    """
    capture_pcap = None

    try:
        # Try opening the pcap file with pyshark
        capture_pcap = pyshark.FileCapture(pcap_file)
    except FileNotFoundError:
        raise FileNotFoundError(f"PCAP file '{pcap_file}' not found.")
    except Exception as e:
        print(f"Error opening pcap file: {e}")
        print("Attempting to repair the pcap file using editcap...")

        # Repair the pcap file using editcap
        repaired_file = f"{pcap_file}.repaired"
        try:
            subprocess.run(["editcap", pcap_file, repaired_file], check=True)
            shutil.move(repaired_file, pcap_file)
            capture_pcap = pyshark.FileCapture(pcap_file)
            print(f"PCAP file repaired and replaced with: {pcap_file}")
        except subprocess.CalledProcessError as e:
            return {"error_message": f"Failed to repair pcap file: {e}"}
        except Exception as e:
            return {"error_message": f"Unexpected error during pcap repair: {e}"}

    # Extract payloads and personal information
    try:
        payloads = extract_payloads_from_pcap(pcap_file)
        personal_informations = extract_pii_and_mac(payloads)
        print(f"Extracted personal information: {personal_informations}")
    except (FileNotFoundError, ValueError) as e:
        print(f"Error during extraction: {e}")
        return {"error_message": f"Error during extraction: {e}"}
    except Exception as e:
        print(f"Unexpected extraction error: {e}")
        return {"error_message": f"Unexpected extraction error: {e}"}

    # If everything is successful, initialize the test result
    test_result = {"test_result": "yes"}

    # Check if personal information exists
    if personal_informations:
        test_result = {
            "test_result": "no",
            "personal_information": [{info["text"], info["entity_type"]} for info in personal_informations]
        }

    return test_result


def start_capture(test_info):
    """
    Starts the Personal Information test by running tshark, and capturing network traffic.
    """
    print("Step 1 of Personal Information: Started")
    try:
        # connect to the database
        dbt = DBTests()
        dbt.connectDB(db_file)
        
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        status = test_info["status"]

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status="running", start_time=str(datetime.datetime.now()))

        next_step_number = step_number
        next_status = status
        next_input_data = {}
        next_output_data = {}
        test_type = test_info["test_type"]

        # get the device interface and ip address
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(device_id=dev_id)
        dbd.disconnectDB()

        device_interface = dev_info['interface']
        device_mac = dev_info['mac']
        pcap_name = f"{data_dir}/test_{test_type}_{dev_id}_{instance_id}.pcap"

        # Check if data_dir exists, if not create it
        if not os.path.exists(data_dir):
            os.makedirs(data_dir)
            print(f"Directory {data_dir} created.")

        # Start tshark capture# Capture only device MAC traffic, excluding supported protocols in capture filter 
        filter_parts = [
            f"ether src host {device_mac}",
            "not arp",
            "not icmp",
            "not icmp6",
            "not stp",
            "not igmp"
        ]

        tshark_filter = " and ".join(filter_parts)

        tshark_cmd = [
            "tshark",
            "-i", device_interface,
            "-f", tshark_filter,
            "-w", pcap_name
        ]

        # Avvia tshark e monitora il tempo di cattura
        tshark_proc = subprocess.Popen(tshark_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        tshark_pid = tshark_proc.pid

        tshark_time = 60  # Tempo di cattura in secondi
        start_time = time.time()  # Memorizza l'ora di inizio

        # Loop per monitorare il tempo di cattura
        while time.time() - start_time < tshark_time + 10:
            # Controlla se tshark ha terminato
            return_code = tshark_proc.poll()
            if return_code is not None:
                print("Tshark process has finished or was killed externally.")
                break

            time.sleep(10)  # Attendi per 10 secondi per evitare un ciclo troppo pesante

            # Calcola il tempo rimanente
            remaining_time = int(tshark_time - (time.time() - start_time))
            if remaining_time < 0:
                remaining_time = 0

            # Solo aggiorna il database se il tempo rimanente cambia
            if "eta" not in next_output_data or next_output_data["eta"] != remaining_time:
                next_output_data["eta"] = remaining_time
                dbt.update_test_info(instance_id=instance_id, output_data=next_output_data)
                print(f"Remaining capture time: {remaining_time} seconds")

        # Se tshark non è ancora terminato, termina il processo dopo il timeout
        if tshark_proc.poll() is None:
            print("Time limit reached. Killing tshark...")
            tshark_proc.terminate()
            tshark_proc.wait()  # Attendi che tshark termini
            print("Tshark process terminated after time limit.")

        # Aggiungi informazioni di input/output al database
        next_status = "pending"
        next_input_data = {
            "tshark_pid": tshark_pid,
            "pcap_name": pcap_name
        }
        next_step_number = next_step_number + 1
        next_output_data = {"return_code": "success", "step_number": next_step_number, "step_results": {},
                            "output_for_user": {}}

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status=next_status, step_number=next_step_number,
                             input_data=next_input_data, output_data=next_output_data)
        dbt.disconnectDB()

    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                             input_data={}, output_data={}, end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
        print("Generic error in Step 1 of Personal Information Test:")
        traceback.print_exc()
    print("Step 1 of Personal Information: Finished")
    return


def stop_and_analyze(test_info):
    """
            Stops the tshark process and analyzes the captured pcap file.
    """
    print("Step 2 of Personal Information: Started")
    try:
        dbt = DBTests()
        dbt.connectDB(db_file)
        step_number = test_info["step_number"]
        instance_id = test_info["instance_id"]
        status = test_info["status"]
        dbt.update_test_info(instance_id=instance_id, status="running")

        next_step_number = step_number
        next_status = status
        next_input_data = {}

        input_data = json.loads(test_info["input_data"])
        print(input_data)
        # get the device interface and ip address
        dev_id = test_info["device_id"]
        dbd = DBDevices()
        dbd.connectDB(db_file)
        dev_info = dbd.get_device_info(device_id=dev_id)
        dbd.disconnectDB()

        pcap_name = input_data["pcap_name"]
        tshark_pid = input_data["tshark_pid"]

        if is_tshark_process(tshark_pid):  # Assicurati che tshark_pid sia definito
            try:
                proc = psutil.Process(tshark_pid)
                if proc.is_running():
                    proc.terminate()  # Tenta di terminare il processo
                    try:
                        proc.wait(timeout=20)  # Aspetta che il processo termini
                    except psutil.TimeoutExpired:
                        print(f"Timeout: Process {tshark_pid} did not terminate in time.")
                        proc.kill()
                        proc.wait(timeout=5)
                else:
                    print(f"Process {tshark_pid} is not running.")
            except psutil.NoSuchProcess:
                print(f"Process {tshark_pid} does not exist anymore.")
            except Exception as e:
                print(f"Unexpected error while handling process {tshark_pid}: {e}")
        else:
            print(f"Process with PID {tshark_pid} is not 'tshark'.")

        try:
            os.waitpid(tshark_pid, 0)  # Rimuove il processo zombie
            print(f"Zombie process {tshark_pid} cleaned up.")
        except ChildProcessError:
            print(f"No zombie process to clean up for PID {tshark_pid}.")

        test_result = analyze_pcap(pcap_file=pcap_name)

        next_status = "complete"
        next_step_number = next_step_number + 1
        next_output_data = dict()
        next_output_data["res"]=test_result 

           #remove analyzed pcap
        if os.path.exists(pcap_name):
            try:
                os.remove(pcap_name)
                print(f"PCAP file {pcap_name} has been removed successfully.")
            except Exception as e:
                print(f"Failed to remove PCAP file {pcap_name}: {e}")
        else:
            print(f"PCAP file {pcap_name} does not exist, so cannot be removed.")

        # update the test status in the database
        dbt.update_test_info(instance_id=instance_id, status=next_status, step_number=next_step_number,
                             input_data=next_input_data, output_data=next_output_data, end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()


        
    except Exception as e:
        dbt.update_test_info(instance_id=instance_id, status="failed", step_number=next_step_number-1,
                         input_data={}, output_data={},end_time=str(datetime.datetime.now().replace(microsecond=0)))
        dbt.disconnectDB()
        print("Generic error in Step 2 of Personal Information Test:")
        traceback.print_exc()
   

    print("Step 2 of Personal Information : Finished")



def exec(test_info):
    step_number = test_info.get("step_number")
    if step_number == 0:
        start_capture(test_info)
    elif step_number == 1:
        stop_and_analyze(test_info)
    # ....