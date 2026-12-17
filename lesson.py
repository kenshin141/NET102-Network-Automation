from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException

router_device = {
    'device_type': 'cisco_ios_telnet',
    'host': '192.168.10.58',   # Fixed: 'ip' -> 'host', removed trailing spaces
    'port': 32770,
    'username': 'admin',
    'password': 'eve123',
    'secret': 'eve123',
}

try:
    print("Connecting to the router...")
    net_connect = ConnectHandler(**router_device)
    print("Connected successfully!")
    net_connect.enable()

    commands_to_run = [
        "show running-config",
        "show ip interface brief",
        "show version",
    ]

    for cmd in commands_to_run:
        print(f"\nExecuting command: {cmd} ---")
        output = net_connect.send_command(cmd)
        print(output)

    net_connect.disconnect()
    print("\nDisconnected successfully.")

except NetmikoAuthenticationException:
    print("Connection failed: Authentication error. Check username/password/secret.")
except NetmikoTimeoutException:
    print("Connection failed: Timeout. Check the IP, port, and that the device is reachable.")
except Exception as e:
    print(f"Connection failed: {e}")