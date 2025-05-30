## Installation Guide

Follow these steps to set up the project:

### 1. Install Dependencies

- **hostapd** (for access point functionality)
- **isc-dhcp-server** (DHCP server)
- **sqlite3**
- **Python 3 requirements** (see [`requirements.txt`](requirements.txt) if available)

```sh
sudo apt update
sudo apt install hostapd isc-dhcp-server sqlite3 python3-pip
pip3 install -r requirements.txt
```

### 2. Configure `isc-dhcp-server`

#### 2.1 Edit `dhcpd.conf`

For each network, add the following lines inside the `subnet` block in `/etc/dhcp/dhcpd.conf`:

```dhcpd
on commit {
    set clip = binary-to-ascii(10, 8, ".", leased-address);
    set clhw = binary-to-ascii(16, 8, ":", substring(hardware, 1, 6));
    set dhcp_name = pick-first-value(option host-name, "unknown");
    execute("/opt/mulini/on-connect.py",clhw,clip,dhcp_name);
}
```

#### 2.2 Run `isc-dhcp-server` as root

Edit `/etc/systemd/system/multi-user.target.wants/isc-dhcp-server.service` and replace:

```
exec dhcpd -user dhcpd -group dhcpd
```
with:
```
exec dhcpd
```

#### 2.3 Configure AppArmor

Install AppArmor utilities and set `isc-dhcp-server` to complain mode:

```sh
sudo apt install apparmor-utils
sudo aa-complain /usr/sbin/dhcpd
```

---

Refer to the project documentation for further details or troubleshooting.
