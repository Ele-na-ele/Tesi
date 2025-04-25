import nmap3
nmap = nmap3.Nmap()
results = nmap.scan_top_ports("10.42.0.227")

print(results)