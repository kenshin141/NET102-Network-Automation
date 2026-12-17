
from flask import Flask, render_template, request, jsonify
import yaml
import socket
import subprocess
import platform

from pathlib import Path

from netmiko.exceptions import (
    NetmikoTimeoutException,
    NetmikoAuthenticationException
)

from crud_operations import NetworkManager


app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
INVENTORY_FILE = BASE_DIR / "devices.yaml"


# =====================================================
# 1. LOAD DEVICE INVENTORY
# =====================================================

def load_inventory():
    """Load network devices from devices.yaml."""

    try:
        with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
            inventory = yaml.safe_load(file)

        if not isinstance(inventory, dict):
            print("[-] Invalid inventory format.")
            return {}

        return inventory

    except FileNotFoundError:
        print("[-] devices.yaml not found.")
        return {}

    except yaml.YAMLError as e:
        print(f"[-] YAML parsing error: {e}")
        return {}

    except Exception as e:
        print(f"[-] Inventory loading error: {e}")
        return {}


# =====================================================
# 2. DEVICE STATUS CHECKING
# =====================================================

def check_device_status(device):
    """
    Check network reachability and management connectivity
    separately using ping and SSH/Telnet TCP ports.
    """

    host = device.get("host")
    port = int(device.get("port", 22))

    result = {
        "reachable": False,
        "management": False,
        "management_port": port
    }

    if not host:
        return result

    # ---------------------------------------------
    # CHECK NETWORK REACHABILITY (PING)
    # ---------------------------------------------

    param = "-n" if platform.system().lower() == "windows" else "-c"

    try:
        ping = subprocess.run(
            ["ping", param, "1", host],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=3
        )

        result["reachable"] = ping.returncode == 0

    except Exception as e:
        print(f"[-] Ping error for {host}: {e}")

    # ---------------------------------------------
    # CHECK MANAGEMENT PORT (SSH / TELNET)
    # ---------------------------------------------

    try:
        with socket.create_connection(
            (host, port),
            timeout=2
        ):
            result["management"] = True

    except OSError:
        result["management"] = False

    return result


# =====================================================
# 3. MAIN DASHBOARD
# =====================================================

@app.route("/")
def index():
    """Display dashboard and device connectivity."""

    inventory = load_inventory()
    device_status = {}

    for name, details in inventory.items():

        status = check_device_status(details)

        device_status[name] = {
            "host": details.get("host", "Unknown"),
            "online": status["management"],
            "reachable": status["reachable"],
            "management_port": status["management_port"]
        }

    return render_template(
        "index.html",
        status=device_status,
        devices=inventory
    )


# =====================================================
# 4. CRUD EXECUTION API
# =====================================================

@app.route("/execute", methods=["POST"])
def execute_crud():

    data = request.get_json(silent=True) or {}

    device_name = data.get("device")
    action = data.get("action")

    inventory = load_inventory()

    # ---------------------------------------------
    # VALIDATE DEVICE
    # ---------------------------------------------

    if not device_name or device_name not in inventory:
        return jsonify({
            "status": "error",
            "message": "Invalid device selection."
        }), 400

    # ---------------------------------------------
    # VALIDATE ACTION
    # ---------------------------------------------

    allowed_actions = [
        "read_brief",
        "read_vlan",
        "read_backup",
        "create_loopback",
        "create_vlan",
        "update_desc",
        "update_state",
        "delete_loopback",
        "delete_vlan"
    ]

    if action not in allowed_actions:
        return jsonify({
            "status": "error",
            "message": "Invalid or unsupported CRUD operation."
        }), 400

    manager = NetworkManager(inventory[device_name])

    try:

        print("\n" + "=" * 50)
        print(f"DEVICE: {device_name}")
        print(f"ACTION: {action}")
        print("=" * 50)

        # -----------------------------------------
        # CONNECT TO DEVICE
        # -----------------------------------------

        if not manager.connect():

            return jsonify({
                "status": "error",
                "message": (
                    f"Unable to connect to {device_name}. "
                    "Check management IP, port, credentials, "
                    "and device availability."
                )
            }), 503

        output = ""

        # -----------------------------------------
        # READ OPERATIONS
        # -----------------------------------------

        if action == "read_brief":

            output = manager.get_interface_brief()

        elif action == "read_vlan":

            output = manager.get_vlan_brief()

        elif action == "read_backup":

            output = manager.backup_running_config()

        # -----------------------------------------
        # CREATE OPERATIONS
        # -----------------------------------------

        elif action == "create_loopback":

            lb_id = data.get("lb_id")
            ip = data.get("ip")
            mask = data.get(
                "mask",
                "255.255.255.255"
            )

            output = manager.create_loopback(
                lb_id,
                ip,
                mask
            )

        elif action == "create_vlan":

            vlan_id = data.get("vlan_id")
            vlan_name = data.get("vlan_name")

            output = manager.create_vlan(
                vlan_id,
                vlan_name
            )

        # -----------------------------------------
        # UPDATE OPERATIONS
        # -----------------------------------------

        elif action == "update_desc":

            interface = data.get("interface")
            description = data.get("description")

            output = manager.update_interface_description(
                interface,
                description
            )

        elif action == "update_state":

            interface = data.get("interface")
            state = data.get("state")

            output = manager.update_interface_state(
                interface,
                state
            )

        # -----------------------------------------
        # DELETE OPERATIONS
        # -----------------------------------------

        elif action == "delete_loopback":

            lb_id = data.get("lb_id")

            output = manager.delete_loopback(lb_id)

        elif action == "delete_vlan":

            vlan_id = data.get("vlan_id")

            output = manager.delete_vlan(vlan_id)

        # -----------------------------------------
        # SUCCESS RESPONSE
        # -----------------------------------------

        print(f"[+] {action} completed on {device_name}.")

        return jsonify({
            "status": "success",
            "device": device_name,
            "action": action,
            "message": str(output)
        })

    # =================================================
    # ERROR HANDLING
    # =================================================

    except NetmikoAuthenticationException:

        return jsonify({
            "status": "error",
            "message": (
                "Authentication failed. "
                "Check username and password."
            )
        }), 401

    except NetmikoTimeoutException:

        return jsonify({
            "status": "error",
            "message": (
                "Connection timed out during the operation. "
                "Check the device and management connection."
            )
        }), 504

    except (ValueError, RuntimeError) as e:

        return jsonify({
            "status": "error",
            "message": str(e)
        }), 400

    except Exception as e:

        print(f"[-] Unexpected error: {e}")

        return jsonify({
            "status": "error",
            "message": f"Unexpected error: {str(e)}"
        }), 500

    finally:

        # Always close the device connection
        manager.disconnect()


# =====================================================
# 5. APPLICATION START
# =====================================================

if __name__ == "__main__":

    print("\n" + "=" * 55)
    print("          NETWORK AUTOMATION DASHBOARD")
    print("=" * 55)

    inventory = load_inventory()

    print(f"\nLoaded devices: {len(inventory)}")

    for name, details in inventory.items():

        print(
            f"Device: {name:<8} "
            f"IP: {details.get('host', 'Unknown'):<18} "
            f"Port: {details.get('port', 22)}"
        )

    print("\nDashboard URL: http://127.0.0.1:5000")
    print("=" * 55 + "\n")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
