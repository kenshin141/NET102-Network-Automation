import yaml
import sys
from crud_operations import NetworkManager

def load_inventory(filename="devices.yaml"):
    try:
        with open(filename, "r") as file:
            return yaml.safe_load(file)
    except FileNotFoundError:
        print(f"[-] Error: {filename} not found.")
        sys.exit(1)
    except yaml.YAMLError as exc:
        print(f"[-] Error parsing YAML file: {exc}")
        sys.exit(1)

def select_device(inventory):
    print("\nAvailable Devices:")
    devices = list(inventory.keys())
    for idx, device in enumerate(devices, 1):
        print(f"{idx}. {device} ({inventory[device]['host']})")
    
    try:
        choice = int(input("Select a device by number: ")) - 1
        if 0 <= choice < len(devices):
            return devices[choice], inventory[devices[choice]]
        else:
            print("[-] Invalid selection.")
            return None, None
    except ValueError:
        print("[-] Please enter a valid number.")
        return None, None

def main_menu():
    inventory = load_inventory()
    manager = None

    while True:
        print("\n" + "="*40)
        print("   AUTOMATED NETWORK CRUD TOOL")
        print("="*40)
        print("1. Connect to a Device")
        print("2. Read: Show IP Interface Brief")
        print("3. Read: Backup Running Config")
        print("4. Create: Loopback Interface")
        print("5. Create: VLAN")
        print("6. Update: Interface Description")
        print("7. Update: Interface State (Shutdown/No Shutdown)")
        print("8. Delete: Loopback Interface")
        print("9. Delete: VLAN")
        print("0. Exit")
        print("="*40)
        
        choice = input("Enter your choice: ")

        if choice == '1':
            if manager:
                manager.disconnect()
            dev_name, dev_params = select_device(inventory)
            if dev_params:
                manager = NetworkManager(dev_params)
                if not manager.connect():
                    manager = None # Reset if connection failed
        
        elif choice == '0':
            if manager:
                manager.disconnect()
            print("Exiting...")
            break
            
        # Ensure user is connected before allowing operations
        elif choice in ['2', '3', '4', '5', '6', '7', '8', '9']:
            if not manager:
                print("[-] Please connect to a device first (Option 1).")
                continue

            try:
                if choice == '2':
                    manager.get_interface_brief()
                elif choice == '3':
                    manager.backup_running_config()
                
                elif choice == '4':
                    lb_id = input("Enter Loopback ID (e.g., 1): ")
                    ip = input("Enter IP address (e.g., 10.0.0.1): ")
                    mask = input("Enter Subnet Mask (e.g., 255.255.255.0): ")
                    manager.create_loopback(lb_id, ip, mask)
                
                elif choice == '5':
                    vlan_id = input("Enter VLAN ID (e.g., 10): ")
                    vlan_name = input("Enter VLAN Name: ")
                    manager.create_vlan(vlan_id, vlan_name)
                
                elif choice == '6':
                    intf = input("Enter Interface (e.g., GigabitEthernet0/0): ")
                    desc = input("Enter Description: ")
                    manager.update_interface_description(intf, desc)
                
                elif choice == '7':
                    intf = input("Enter Interface (e.g., GigabitEthernet0/0): ")
                    state = input("Enter state ('shutdown' or 'no shutdown'): ")
                    manager.update_interface_state(intf, state)
                
                elif choice == '8':
                    lb_id = input("Enter Loopback ID to delete (e.g., 1): ")
                    confirm = input(f"Are you sure you want to delete Loopback{lb_id}? (y/n): ")
                    if confirm.lower() == 'y':
                        manager.delete_loopback(lb_id)
                    else:
                        print("Deletion cancelled.")
                
                elif choice == '9':
                    vlan_id = input("Enter VLAN ID to delete: ")
                    confirm = input(f"Are you sure you want to delete VLAN {vlan_id}? (y/n): ")
                    if confirm.lower() == 'y':
                        manager.delete_vlan(vlan_id)
                    else:
                        print("Deletion cancelled.")
            
            except Exception as e:
                print(f"[-] An error occurred during execution: {e}")
        else:
            print("[-] Invalid choice. Please try again.")

if __name__ == "__main__":
    main_menu()