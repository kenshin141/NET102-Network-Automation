from flask import Flask, render_template, request, jsonify
import yaml
import platform
import subprocess
from crud_operations import NetworkManager

app = Flask(__name__)

def load_inventory():
    """Loads the devices.yaml file."""
    try:
        with open('devices.yaml', 'r') as file:
            return yaml.safe_load(file)
    except Exception as e:
        print(f"Error loading YAML: {e}")
        return {}

def ping_device(host):
    """Pings a device to check if it's online for the dashboard."""
    param = '-n' if platform.system().lower() == 'windows' else '-c'
    command = ['ping', param, '1', '-w', '1000', host]
    try:
        output = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return output.returncode == 0
    except Exception:
        return False

@app.route('/')
def index():
    """Renders the main dashboard and checks device statuses."""
    inventory = load_inventory()
    device_status = {}
    for name, details in inventory.items():
        device_status[name] = {
            'host': details['host'],
            'online': ping_device(details['host'])
        }
    return render_template('index.html', status=device_status)

@app.route('/execute', methods=['POST'])
def execute_crud():
    """Handles the CRUD requests from the frontend buttons."""
    data = request.json
    device_name = data.get('device')
    action = data.get('action')
    
    inventory = load_inventory()
    if device_name not in inventory:
        return jsonify({"status": "error", "message": f"Device {device_name} not found in inventory."})

    # Initialize the NetworkManager from crud_operations.py
    manager = NetworkManager(inventory[device_name])
    
    try:
        # 1. Connect to the device
        if not manager.connect():
            return jsonify({"status": "error", "message": "Connection failed. Device might be offline or credentials are wrong."})

        output = ""

        # 2. Execute the requested action
        if action == 'read_brief':
            output = manager.connection.send_command("show ip interface brief")
            
        elif action == 'read_backup':
            output = manager.backup_running_config()
            
        elif action == 'create_loopback':
            lb_id = data.get('lb_id')
            ip = data.get('ip')
            mask = '255.255.255.255' # Default mask for loopbacks
            manager.create_loopback(lb_id, ip, mask)
            output = f"Loopback{lb_id} created and saved successfully."
            
        elif action == 'update_desc':
            intf = data.get('interface')
            desc = data.get('description')
            manager.update_interface_description(intf, desc)
            output = f"Interface {intf} description updated to '{desc}' and saved."
            
        elif action == 'delete_loopback':
            lb_id = data.get('lb_id')
            manager.delete_loopback(lb_id)
            output = f"Loopback{lb_id} deleted and saved successfully."

        # 3. Disconnect gracefully
        manager.disconnect()
        
        return jsonify({"status": "success", "message": output})

    except Exception as e:
        # Catch any Netmiko or script errors
        return jsonify({"status": "error", "message": f"An error occurred: {str(e)}"})

if __name__ == '__main__':
    # Runs the app on http://127.0.0.1:5000
    app.run(debug=True, port=5000)