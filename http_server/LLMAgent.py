import subprocess
from langgraph.prebuilt import create_react_agent
from langchain_mistralai.chat_models import ChatMistralAI
from langchain.tools import tool
import tempfile
from typing import List
from langchain_core.messages import convert_to_messages
import os
import sys
import datetime
import threading, time, configparser

config_file = "/opt/mulini/config.ini"
if not os.path.exists(config_file):
    print(f"Configuration file {config_file} not found. Please check the path.")
    sys.exit(1)
# Read the configuration file
config = configparser.ConfigParser()
config.read(config_file)
# Get the device folder
try:
    basic_folder = config['GENERAL']['BasicFolder']
except KeyError:
    print("Error: BasicFolder not found in config.ini")
    sys.exit(1)
    

basic_provision = '''Provision 5.1-1 Where passwords are used to authenticate users against the device or for machine-to-machine 
authentication, and in any state other than the factory default, all consumer IoT device passwords shall be unique per 
device or defined by the user.'''
basic_ip = "127.0.0.1"

@tool
def capture_traffic_with_tshark(target_ip: str, duration: int) -> str:
    """
    Captures network traffic on the wlp2s0 interface for a given duration, targeting a specific device IP.

    Args:
        target_ip (str): The IP address of the target device.
        duration (int): Duration of the capture in seconds.

    Returns:
        str: The absolute path of the resulting pcap file.
    """
    try:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"capture_{target_ip.replace('.', '_')}_{timestamp}.pcap"

        print(f"[DEBUG] Starting tshark capture on wlp2s0 for {duration}s for IP {target_ip}")

        command = [
            "tshark",
            "-i", "wlp2s0",
            "-a", f"duration:{duration}",
            "-f", f"host {target_ip}",
            "-w", output_file
        ]

        subprocess.run(command, check=True)

        print(f"[DEBUG] Capture complete: {output_file}")
        return os.path.abspath(output_file)

    except Exception as e:
        print(f"[ERROR] Error capturing traffic: {str(e)}")
        return f"Error: {str(e)}"



@tool
def filter_pcap_with_tshark(pcap_path: str, display_filter: str) -> str:
    """
    Applies a tshark display filter to a pcap file and saves the filtered results to a new pcap.

    This function is designed to be used as a tool within a React agent, allowing you to reduce the size of a pcap file
    by filtering out irrelevant protocols or extracting only the information of interest for further analysis.
    It is particularly useful after capturing a pcap file, to obtain a more focused pcap containing only the relevant data,
    such as a specific protocol (e.g., HTTP, TCP), or to exclude unnecessary traffic like DHCP or ARP.

    Args:
        pcap_path (str): The absolute path to the original pcap file to apply the filter to.
        display_filter (str): The tshark display filter to apply (e.g., "http", "tcp.port == 80", 
                              "not arp and not dhcp"). This filter allows you to select only the packets relevant 
                              to your analysis or exclude unwanted traffic.

    Returns:
        str: The absolute path to the filtered pcap file, containing only the packets that match the specified filter.

    Example:
        If you want to extract only HTTP packets from a pcap file, you could use a filter like:
        "http". This will produce a new pcap file containing only HTTP traffic.
        
        Alternatively, if you want to remove ARP and DHCP packets, you can use a filter like:
        "not arp and not dhcp".

    Note:
        This function requires tshark to be installed and available on the system to perform the filtering.
    """

    try:
        filtered_path = pcap_path.replace(".pcap", "_filtered.pcap")
        print(f"[DEBUG] Filtering pcap with filter: {display_filter}")

        command = [
            "tshark",
            "-r", pcap_path,
            "-Y", display_filter,
            "-w", filtered_path
        ]

        subprocess.run(command, check=True)

        print(f"[DEBUG] Filtered pcap saved to: {filtered_path}")
        return os.path.abspath(filtered_path)

    except Exception as e:
        print(f"[ERROR] Error filtering pcap: {str(e)}")
        return f"Error: {str(e)}"


@tool
def extract_pcap_headers_to_csv(pcap_path: str) -> str:
    """
    Extracts packet header information from a pcap file and saves it as CSV, including dynamically detected protocols
    above the transport layer. 

    Args:
        pcap_path (str): Path to the pcap file to analyze.

    Returns:
        str: The textual content of the resulting CSV file.
    """
    try:
        print(f"[DEBUG] Extracting headers from: {pcap_path}")
        csv_path = pcap_path.replace(".pcap", "_headers.csv")

        # Fields to extract, including IP and transport layer
        fields = [
            "_ws.col.Time", "frame.number", "frame.len",
            "ip.src", "ip.dst", "ip.proto", "tcp.srcport",
            "tcp.dstport", "udp.srcport", "udp.dstport",
            "frame.protocols"
        ]

        # Build the tshark command
        command = [
            "tshark",
            "-r", pcap_path,
            "-T", "fields",
            *(["-e", field] for field in fields),
            "-E", "header=y",
            "-E", "separator=,", 
            "-E", "quote=d",
            "-E", "occurrence=f"
        ]

        # Flatten the command list
        command = [item for sublist in command for item in (sublist if isinstance(sublist, list) else [sublist])]

        # Run the tshark command and save output to CSV
        with open(csv_path, "w") as f:
            subprocess.run(command, stdout=f, check=True)

        print(f"[DEBUG] Headers saved to: {csv_path}")

        # Read the saved CSV file and process the output
        with open(csv_path, "r") as f:
            csv_content = f.read()

        # Add dynamic protocol extraction for each packet
        modified_csv = []
        for line in csv_content.splitlines():
            fields = line.split(",")
            protocols = fields[-1]  # The last field contains the protocol stack

            # Only include protocols above the transport layer (starting from application layer)
            if protocols:
                protocol_list = protocols.split(":")[1:]  # Skip the first one (ip, tcp, udp)
                protocol_list = [protocol.strip() for protocol in protocol_list]
                # Add the protocol list as a new column
                modified_csv.append(line + "," + "|".join(protocol_list))
            else:
                modified_csv.append(line + ",")

        # Join all lines with newlines
        final_csv_content = "\n".join(modified_csv)
        return final_csv_content

    except Exception as e:
        print(f"[ERROR] Error extracting headers: {str(e)}")
        return f"Error: {str(e)}"


@tool
def run_nmap_syn_scan(target_ip):
    """
    Executes a SYN scan (-sS) using sudo nmap on the specified target IP address.
 
    Args:
        target_ip (str): The IP address of the target device.
 
    Returns:
        str: The output from the nmap scan as a string.
    """
    print("[DEBUG] Starting SYN scan on:", target_ip)
 
    try:
        # Build the command
        command = ["sudo", "nmap", "-sS", target_ip]
 
        # Execute the command and capture output
        result = subprocess.run(command, capture_output=True, text=True, check=True)
 
        print("[DEBUG] Command executed successfully.")
        print("[DEBUG] Output:")
        #print(result.stdout)
 
        return result.stdout
 
    except subprocess.CalledProcessError as e:
        print("[ERROR] Command failed with error:")
        print(e.stderr)
        return f"Error executing nmap: {e.stderr}"
    except Exception as ex:
        print("[ERROR] Unexpected error:", str(ex))
        return f"Unexpected error: {str(ex)}"

@tool
def run_nmap_scan(target_ip: str, options: List[str]) -> str:
    """
Performs a network scan on the specified target using Nmap with customizable options.

Use this tool to gather information about open ports, running services, OS detection, or vulnerabilities on the target host.

Args:
    target_ip (str): The IP address or hostname of the target device.
    options (List[str]): A list of valid Nmap command-line options that define the type of scan.
        - For fast scans, use: ["-T4", "-F"]
        - For full TCP scans: ["-sS", "-p-", "-T4"]
        - For service/version detection: ["-sS", "-sV", "-T4"]
        - For OS detection: ["-sS", "-O", "-T4"]
        - For UDP: ["-sU", "-p", "53,123"]
    
    Avoid using unusual or conflicting flags. Combine only necessary, compatible options.

Returns:
    str: The full textual output from the Nmap scan.
    
Note:
    This tool assumes the system has Nmap installed and may require sudo privileges for certain scan types (e.g., -sS, -O, -sU).
"""
    
    print(f"[DEBUG] Starting nmap scan on: {target_ip} with options: {options}")

    try:
        # Build the command
        command = ["sudo", "nmap"] + options + [target_ip]

        # Execute the command and capture output
        result = subprocess.run(command, capture_output=True, text=True, check=True)

        print("[DEBUG] Command executed successfully.")
        return result.stdout

    except subprocess.CalledProcessError as e:
        print("[ERROR] Command failed with error:")
        print(e.stderr)
        return f"Error executing nmap: {e.stderr}"
    except Exception as ex:
        print("[ERROR] Unexpected error:", str(ex))
        return f"Unexpected error: {str(ex)}"



@tool
def run_hydra_attack(device_ip, service_name, port):
    """
    Executes a brute-force attack using Hydra on the specified IP and service.
 
    Args:
        device_ip (str): The IP address of the target device.
        service_name (str): The service to target (e.g., telnet, ssh, ftp).
        port (int): The port number on which the service is running.
 
    Returns:
        str: The output from the Hydra scan as a string.
    """
    print("[DEBUG] Starting Hydra attack on:", device_ip, "Service:", service_name, "Port:", port)
 
    # Static path to combo list (user:pass file)
    comboList = basic_folder + "/http_server/mulini_tests/auxiliary/combo.txt"
 
    try:
        # Build the command
        command = [
            "hydra", "-C", comboList,
            "-s", str(port), "-V", device_ip, service_name,
            "-f"
        ]
 
        # Execute the command and capture output
        result = subprocess.run(command, capture_output=True, text=True, check=True)
 
        print("[DEBUG] Command executed successfully.")
        print("[DEBUG] Output:")
        #print(result.stdout)
 
        return result.stdout
 
    except subprocess.CalledProcessError as e:
        print("[ERROR] Command failed with error:")
        print(e.stderr)
        return f"Error executing Hydra: {e.stderr}"
    except Exception as ex:
        print("[ERROR] Unexpected error:", str(ex))
        return f"Unexpected error: {str(ex)}"




 ##########################################################################
def pretty_print_message(message, indent=False, log_file=None):
    pretty_message = message.pretty_repr(html=True)
    if not indent:
        print(pretty_message)
        if log_file:
            log_file.write(pretty_message + "\n")
        return
    indented = "\n".join("\t" + c for c in pretty_message.split("\n"))
    print(indented)
    if log_file:
        log_file.write(indented + "\n")


def pretty_print_messages(update, last_message=False, log_file=None):
    is_subgraph = False
    if isinstance(update, tuple):
        ns, update = update
        if len(ns) == 0:
            return
        graph_id = ns[-1].split(":")[0]
        header = f"Update from subgraph {graph_id}:\n"
        print(header)
        if log_file:
            log_file.write(header)
        is_subgraph = True

    for node_name, node_update in update.items():
        update_label = f"Update from node {node_name}:\n"
        if is_subgraph:
            update_label = "\t" + update_label
        print("LABEL:",update_label)
        if log_file:
            log_file.write(update_label)

        messages = convert_to_messages(node_update["messages"])
        if last_message:
            messages = messages[-1:]
        for m in messages:
            pretty_print_message(m, indent=is_subgraph, log_file=log_file)
        print("\n")
        if log_file:
            log_file.write("\n")

 
class LLMAgent():
    def __init__(self):
        self.llm = ChatMistralAI(
            api_key="USTYFouyWmuRY513xYIoW57EYEyPGWMl",  # Imposta la tua chiave API #API DI VIN: 1dsNDFW3QpWJuGrn5dbVnrJDWeB2WZMh #API DI SARA: vyjyN4V2Luil3GDL8XJuTx25N2cChTEf # API FABIO: USTYFouyWmuRY513xYIoW57EYEyPGWMl
            model="mistral-large-latest",  # O "mistral-medium", "mistral-large-latest"
            temperature=0
        )
        self.llm_with_tools = None
        self.research_agent = None
        
    def init_agent(self, prompt=None):
        self.llm_with_tools = self.llm.bind_tools([run_nmap_syn_scan, run_hydra_attack, capture_traffic_with_tshark, filter_pcap_with_tshark])
        
        init_prompt = prompt if prompt else '''You are running in an access point with Linux OS providing network to an IoT device.
            You are a security test agent that receives:

            - A **security provision** (e.g. "The device must not have a default password").
            - An **IP address** of the IoT device to test.

            You must **automatically verify compliance** with the provision by using **zero, one, or multiple** of the tools you have available.

            ## INSTRUCTIONS:

            - First, analyze the **provision** and **explain in steps** what must be verified.
            - Then, **decide which tools are strictly necessary** to check this provision, based on what each tool can do.
            - Call only the necessary tools.
            - After executing, analyze the results and explain if the device is COMPLIANT or NOT COMPLIANT.
            - Always end with a final line: either `COMPLIANT` or `NOT COMPLIANT` (in uppercase).

            If a check is not possible with available tools, explain why and return `UNKNOWN`.'''
            
        self.research_agent = create_react_agent(
            model=self.llm_with_tools,
            tools=[run_nmap_syn_scan, run_hydra_attack, capture_traffic_with_tshark, filter_pcap_with_tshark],
            prompt=(init_prompt),
            name="research_agent",
        )

    def run(self,provision=basic_provision,ip=basic_ip,background=False):
        if background:
            print("Running agent in background...")
            thread = threading.Thread(target=self.run_provision, args=(provision, ip), daemon=True)
            thread.start()
        else:
            print("Running agent in foreground...")
            self.run_provision(provision, ip)
    
    def run_provision(self,provision=basic_provision,ip=basic_ip):
        cont = 0
        for chunk in self.research_agent.stream({"messages": [{"role": "user", "content": "The provision is: "+provision+" The ip address is "+ip}]}):    
            chunk_file="chunk_"+str(cont)+".txt"
            print(f"Writing chunk {cont} to {chunk_file}")
            with open(chunk_file, "w+", encoding="utf-8") as log_file:
                pretty_print_messages(chunk,log_file=log_file)
            cont+=1



def main():
    agent = LLMAgent()
    print("Initializing agent...")
    agent.init_agent()
    print("Agent initialized.")
    
    # Example usage
    provision = basic_provision
    ip = basic_ip
    
    
    agent.run(provision, ip, background=True)
    
    for i in range(10):
        print(f"Main thread is doing something else... {i}")
        time.sleep(1)
    
    

if __name__ == "__main__":
    main()

