import subprocess
import re

# Target IP address
target = "10.42.0.227"

# Nmap command: scan all TCP and UDP ports with progress stats every 10 seconds
command = ["sudo", "nmap", "-p-", "-sS", "-sU", "--stats-every", "10s", target]

# Start the subprocess
process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

# Variables to hold remaining time and open ports
remaining_seconds = None
open_ports = []

# Compile regular expressions once
etc_re = re.compile(r"ETC: .*?\(([\d:]+) remaining\)")
port_re = re.compile(r"(\d+)/(\w+)\s+(open(?:\|filtered)?)")

def parse_remaining_time(line):
    """Extract remaining time from a line and return it in seconds."""
    match = etc_re.search(line)
    if match:
        time_str = match.group(1)  # e.g., "0:01:22"
        parts = list(map(int, time_str.split(":")))
        if len(parts) == 3:
            h, m, s = parts
        elif len(parts) == 2:
            h, m, s = 0, *parts
        else:
            h, m, s = 0, 0, parts[0]
        return h * 3600 + m * 60 + s
    return None

def parse_port_info(line):
    """Extract (port, protocol) if the port is open or open|filtered."""
    match = port_re.search(line)
    if match:
        port = int(match.group(1))
        protocol = match.group(2)
        return (port, protocol)
    return None

# Read the output line by line
for line in process.stdout:
    line = line.strip()
    print(line)

    # Check for remaining time
    new_remaining = parse_remaining_time(line)
    if new_remaining is not None:
        remaining_seconds = new_remaining
        print(f"Remaining time (seconds): {remaining_seconds}")

    # Check for open or open|filtered ports
    port_info = parse_port_info(line)
    if port_info:
        open_ports.append(port_info)

# After scanning is complete
print("\nScan completed.")
print(f"Open or open|filtered ports found: {open_ports}")
