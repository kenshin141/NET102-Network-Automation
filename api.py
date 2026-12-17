
from netmiko import ConnectHandler
from netmiko.exceptions import (
    NetmikoTimeoutException,
    NetmikoAuthenticationException
)

router_device = {
    'device_type': 'cisco_ios',
    'host': '192.168.56.101',
    'port': 22,
    'username': 'admin',
    'password': 'cisco',
    'secret': 'cisco',
    'conn_timeout': 15,
    'auth_timeout': 15,
    'banner_timeout': 15,
}

try:
    print("Connecting to R1 through SSH...")

    net_connect = ConnectHandler(**router_device)

    print("[SUCCESS] Connected to R1!")

    net_connect.enable()
    print("[SUCCESS] Entered enable mode!")

    commands_to_run = [
        "show running-config",
        "show ip interface brief",
        "show version"
    ]

    for cmd in commands_to_run:
        print(f"\nExecuting: {cmd}")
        output = net_connect.send_command(cmd)
        print(output)

    net_connect.disconnect()
    print("\nDisconnected successfully.")

except NetmikoAuthenticationException:
    print("[ERROR] Authentication failed.")
    print("Check your username, password, and enable secret.")

except NetmikoTimeoutException:
    print("[ERROR] Connection timed out.")
    print("Check the router IP and SSH service.")

except Exception as e:
    print(f"[ERROR] {e}")
