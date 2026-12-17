import os
import time
from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException

class NetworkManager:
    def __init__(self, device_params):
        self.device_params = device_params
        self.connection = None

    def connect(self):
        """Establishes connection with error handling."""
        try:
            print(f"\n[+] Connecting to {self.device_params['host']}...")
            
            # We removed fast_cli and session_log so it works with Telnet and SSH
            self.connection = ConnectHandler(
                **self.device_params, 
                global_delay_factor=2
            )
            
            # Enter enable mode if a secret is provided
            if 'secret' in self.device_params:
                self.connection.enable()
            print("[+] Connection successful.")
            return True
        except NetmikoAuthenticationException:
            print(f"[-] Authentication failed for {self.device_params['host']}. Check username/password.")
            return False
        except NetmikoTimeoutException:
            print(f"[-] Timeout connecting to {self.device_params['host']}. Check IP/Port/Network.")
            return False
        except Exception as e:
            print(f"[-] Unexpected error: {e}")
            return False

    def disconnect(self):
        """Closes the connection."""
        if self.connection:
            self.connection.disconnect()
            print(f"[-] Disconnected from {self.device_params['host']}.")

    def save_config(self):
        """Saves running config to startup config."""
        try:
            self.connection.save_config()
            print("[+] Configuration saved (write memory).")
        except Exception as e:
            print(f"[-] Failed to save config: {e}")

    # --- CREATE OPERATIONS ---
    def create_loopback(self, loopback_id, ip_address, mask):
        commands = [
            f"interface Loopback{loopback_id}",
            f"ip address {ip_address} {mask}",
            "no shutdown"
        ]
        self.connection.send_config_set(commands)
        self.save_config()
        self.verify_interface(f"Loopback{loopback_id}")

    def create_vlan(self, vlan_id, vlan_name):
        commands = [
            f"vlan {vlan_id}",
            f"name {vlan_name}"
        ]
        self.connection.send_config_set(commands)
        self.save_config()
        self.verify_vlan(vlan_id)

    # --- READ OPERATIONS ---
    def get_interface_brief(self):
        print(f"\n--- Interface Brief ({self.device_params['host']}) ---")
        output = self.connection.send_command("show ip interface brief")
        print(output)
        return output

    def backup_running_config(self):
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        filename = f"backup_{self.device_params['host']}_{timestamp}.txt"
        output = self.connection.send_command("show running-config")
        
        with open(filename, "w") as f:
            f.write(output)
        print(f"[+] Backup saved to {filename}")
        return f"Backup saved to {filename}"

    # --- UPDATE OPERATIONS ---
    def update_interface_description(self, interface, description):
        commands = [
            f"interface {interface}",
            f"description {description}"
        ]
        self.connection.send_config_set(commands)
        self.save_config()
        self.verify_interface(interface)

    def update_interface_state(self, interface, state):
        """state should be 'shutdown' or 'no shutdown'"""
        commands = [
            f"interface {interface}",
            state
        ]
        self.connection.send_config_set(commands)
        self.save_config()
        self.verify_interface(interface)

    # --- DELETE OPERATIONS ---
    def delete_loopback(self, loopback_id):
        commands = [f"no interface Loopback{loopback_id}"]
        self.connection.send_config_set(commands)
        self.save_config()
        print(f"[+] Loopback{loopback_id} deleted. Verifying...")
        self.connection.send_command(f"show ip interface brief | include Loopback{loopback_id}")

    def delete_vlan(self, vlan_id):
        commands = [f"no vlan {vlan_id}"]
        self.connection.send_config_set(commands)
        self.save_config()
        print(f"[+] VLAN {vlan_id} deleted. Verifying...")
        self.connection.send_command(f"show vlan brief | include {vlan_id}")

    # --- VERIFICATION HELPERS ---
    def verify_interface(self, interface):
        print(f"\n--- Verifying {interface} ---")
        output = self.connection.send_command(f"show ip interface brief | include {interface}")
        print(output if output else "Interface not found or no IP assigned.")

    def verify_vlan(self, vlan_id):
        print(f"\n--- Verifying VLAN {vlan_id} ---")
        output = self.connection.send_command(f"show vlan brief | include {vlan_id}")
        print(output if output else "VLAN not found.")