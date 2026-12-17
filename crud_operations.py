
import re
import ipaddress
import time
import sys
from pathlib import Path

import paramiko
from netmiko import ConnectHandler
from netmiko.exceptions import (
    NetmikoTimeoutException,
    NetmikoAuthenticationException,
)


class NetworkManager:
    """
    Network automation manager using Netmiko.

    Supports:
        CREATE: Loopback interfaces and VLANs
        READ: Interface brief, VLAN brief, running config backup
        UPDATE: Interface descriptions and interface states
        DELETE: Loopback interfaces and VLANs

    Compatible with Cisco IOS devices managed through SSH.
    """

    # =====================================================
    # INITIALIZATION
    # =====================================================

    def __init__(self, device_params):

        if not isinstance(device_params, dict):
            raise TypeError("Device parameters must be a dictionary.")

        self.device_params = device_params.copy()
        self.connection = None
        self.last_error = None

        # Backup directory
        self.backup_dir = (
            Path(__file__).resolve().parent / "backups"
        )

        self.backup_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    # =====================================================
    # CONNECTION MANAGEMENT
    # =====================================================

    def connect(self):
        """
        Establish a Netmiko connection to a Cisco device.

        SSH compatibility settings are retained from devices.yaml.
        """

        if self.connection:
            self.disconnect()

        self.last_error = None

        params = self.device_params.copy()

        try:
            print("\n" + "=" * 55)
            print("[+] CONNECTING TO NETWORK DEVICE")
            print("=" * 55)

            print("PYTHON:", sys.executable)
            print("NETMIKO: Active")
            print("PARAMIKO:", paramiko.__version__)
            print("DEVICE TYPE:", params.get("device_type"))
            print("HOST:", params.get("host"))
            print("PORT:", params.get("port", 22))

            # Connection settings
            params.setdefault("port", 22)
            params.setdefault("conn_timeout", 15)
            params.setdefault("auth_timeout", 15)
            params.setdefault("banner_timeout", 20)
            params.setdefault("global_delay_factor", 2)
            params.setdefault("fast_cli", False)

            # IMPORTANT:
            # Preserve disabled_algorithms from devices.yaml.
            # This is needed for older Cisco SSH implementations.

            self.connection = ConnectHandler(**params)

            # Enter privileged EXEC mode
            secret = params.get("secret")

            if secret:
                if not self.connection.check_enable_mode():
                    self.connection.enable()

            print("[+] Connection successful!")
            print("[+] Privileged access ready.")

            return True

        except NetmikoAuthenticationException as e:
            self.last_error = f"Authentication failed: {e}"

        except NetmikoTimeoutException as e:
            self.last_error = f"Connection timeout: {e}"

        except paramiko.SSHException as e:
            self.last_error = f"SSH negotiation error: {e}"

        except Exception as e:
            self.last_error = (
                f"{type(e).__name__}: {e}"
            )

        print("[-] CONNECTION FAILED")
        print("[-]", self.last_error)

        if self.connection:
            try:
                self.connection.disconnect()
            except Exception:
                pass

        self.connection = None

        return False

    def disconnect(self):
        """Safely disconnect from the network device."""

        if self.connection:

            try:
                self.connection.disconnect()
                print("[+] Disconnected successfully.")

            except Exception as e:
                print(f"[-] Disconnect warning: {e}")

            finally:
                self.connection = None

    def _require_connection(self):
        """Ensure an active device connection exists."""

        if self.connection is None:
            raise RuntimeError(
                "No active device connection. "
                "Connect to the device first."
            )

    # =====================================================
    # VALIDATION HELPERS
    # =====================================================

    @staticmethod
    def _validate_loopback_id(loopback_id):

        value = str(loopback_id).strip()

        if not value.isdigit():
            raise ValueError("Invalid Loopback ID.")

        number = int(value)

        if not 0 <= number <= 2147483647:
            raise ValueError("Loopback ID is out of range.")

        return number

    @staticmethod
    def _validate_vlan_id(vlan_id):

        value = str(vlan_id).strip()

        if not value.isdigit():
            raise ValueError("Invalid VLAN ID.")

        number = int(value)

        if not 1 <= number <= 4094:
            raise ValueError(
                "VLAN ID must be between 1 and 4094."
            )

        return number

    @staticmethod
    def _validate_ip(ip_address):

        try:
            return str(
                ipaddress.IPv4Address(
                    str(ip_address).strip()
                )
            )

        except ipaddress.AddressValueError:
            raise ValueError("Invalid IPv4 address.")

    @staticmethod
    def _validate_mask(mask):

        try:
            return str(
                ipaddress.IPv4Network(
                    f"0.0.0.0/{mask}",
                    strict=False
                ).netmask
            )

        except (ipaddress.AddressValueError, ValueError):
            raise ValueError("Invalid subnet mask.")

    @staticmethod
    def _validate_interface(interface):

        interface = str(interface).strip()

        if not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9/.-]{0,63}",
            interface
        ):
            raise ValueError("Invalid interface name.")

        return interface

    @staticmethod
    def _validate_description(description):

        description = str(description).strip()

        if not description or len(description) > 240:
            raise ValueError(
                "Description must contain 1-240 characters."
            )

        if any(char in description for char in "\r\n;"):
            raise ValueError(
                "Description contains invalid characters."
            )

        return description

    @staticmethod
    def _validate_vlan_name(name):

        name = str(name).strip()

        if not re.fullmatch(
            r"[A-Za-z0-9_.-]{1,32}",
            name
        ):
            raise ValueError(
                "Invalid VLAN name. "
                "Use letters, numbers, _, . or -."
            )

        return name

    # =====================================================
    # CONFIGURATION MANAGEMENT
    # =====================================================

    def save_config(self):
        """
        Save running configuration to startup configuration.
        """

        self._require_connection()

        try:
            output = self.connection.save_config()

            print("[+] Configuration saved successfully.")

            return output or "Configuration saved successfully."

        except Exception as e:
            raise RuntimeError(
                f"Configuration save failed: {e}"
            ) from e

    def _apply_config(self, commands):
        """
        Apply configuration commands.

        Automatically saves the configuration after
        successful command execution.
        """

        self._require_connection()

        if not commands:
            raise ValueError("No configuration commands supplied.")

        print("\n[+] Applying configuration:")
        for command in commands:
            print("   ", command)

        output = self.connection.send_config_set(commands)

        # Detect common Cisco configuration errors
        error_pattern = (
            r"(?im)^\s*%\s*"
            r"(?:Invalid|Incomplete|Ambiguous|Error|Failed)"
        )

        if re.search(error_pattern, output or ""):
            raise RuntimeError(
                f"Device rejected configuration:\n{output}"
            )

        # Save changes
        save_output = self.save_config()

        print("[+] Configuration applied and saved.")

        return (
            f"CONFIGURATION OUTPUT:\n{output}\n\n"
            f"SAVE RESULT:\n{save_output}"
        )

    # =====================================================
    # CREATE OPERATIONS
    # =====================================================

    def create_loopback(
        self,
        loopback_id,
        ip_address,
        mask="255.255.255.255"
    ):
        """Create a Loopback interface with an IPv4 address."""

        self._require_connection()

        loopback_id = self._validate_loopback_id(loopback_id)
        ip_address = self._validate_ip(ip_address)
        mask = self._validate_mask(mask)

        interface = f"Loopback{loopback_id}"

        # Check whether interface already exists
        existing = self.verify_interface(interface)

        if existing.strip():
            raise ValueError(
                f"{interface} already exists."
            )

        commands = [
            f"interface {interface}",
            f"ip address {ip_address} {mask}",
            "no shutdown"
        ]

        output = self._apply_config(commands)

        # Post-operation verification
        verification = self.verify_interface(interface)

        if not verification.strip():
            raise RuntimeError(
                f"{interface} creation could not be verified."
            )

        if ip_address not in verification:
            raise RuntimeError(
                f"Loopback IP verification failed:\n{verification}"
            )

        return (
            f"{interface} created successfully.\n\n"
            f"IP ADDRESS: {ip_address}\n"
            f"SUBNET MASK: {mask}\n\n"
            f"{output}\n\n"
            f"VERIFICATION:\n{verification}"
        )

    def create_vlan(self, vlan_id, vlan_name):
        """Create a VLAN with a specified name."""

        self._require_connection()

        vlan_id = self._validate_vlan_id(vlan_id)
        vlan_name = self._validate_vlan_name(vlan_name)

        existing = self.verify_vlan(vlan_id)

        if re.search(
            rf"(?im)^\s*{vlan_id}\s+",
            existing
        ):
            raise ValueError(
                f"VLAN {vlan_id} already exists."
            )

        commands = [
            f"vlan {vlan_id}",
            f"name {vlan_name}"
        ]

        output = self._apply_config(commands)

        # Post-operation verification
        verification = self.verify_vlan(vlan_id)

        if not re.search(
            rf"(?im)^\s*{vlan_id}\s+{re.escape(vlan_name)}(?:\s|$)",
            verification
        ):
            raise RuntimeError(
                f"VLAN creation verification failed:\n{verification}"
            )

        return (
            f"VLAN {vlan_id} created successfully.\n"
            f"VLAN NAME: {vlan_name}\n\n"
            f"{output}\n\n"
            f"VERIFICATION:\n{verification}"
        )

    # =====================================================
    # READ OPERATIONS
    # =====================================================

    def get_interface_brief(self):
        """Retrieve interface status and IP addresses."""

        self._require_connection()

        output = self.connection.send_command(
            "show ip interface brief",
            read_timeout=30
        )

        print("\n--- INTERFACE BRIEF ---")
        print(output)

        return output

    def get_vlan_brief(self):
        """Retrieve the VLAN database."""

        self._require_connection()

        output = self.connection.send_command(
            "show vlan brief",
            read_timeout=30
        )

        print("\n--- VLAN BRIEF ---")
        print(output)

        return output

    def backup_running_config(self):
        """
        Retrieve running configuration and save it
        to a timestamped text file.
        """

        self._require_connection()

        timestamp = time.strftime("%Y%m%d-%H%M%S")

        host = re.sub(
            r"[^A-Za-z0-9_.-]",
            "_",
            str(self.device_params.get("host", "unknown"))
        )

        filename = f"backup_{host}_{timestamp}.txt"

        filepath = self.backup_dir / filename

        output = self.connection.send_command(
            "show running-config",
            read_timeout=60,
            strip_prompt=True,
            strip_command=True
        )

        if not output or "% Invalid" in output:
            raise RuntimeError(
                "Unable to retrieve running configuration."
            )

        with open(
            filepath,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(output)

        message = (
            f"Running configuration backup saved successfully.\n"
            f"File: {filepath}"
        )

        print("[+] " + message)

        return message

    # =====================================================
    # UPDATE OPERATIONS
    # =====================================================

    def update_interface_description(
        self,
        interface,
        description
    ):
        """Update an interface description."""

        self._require_connection()

        interface = self._validate_interface(interface)
        description = self._validate_description(description)

        commands = [
            f"interface {interface}",
            f"description {description}"
        ]

        output = self._apply_config(commands)

        # Verify the updated description
        verification = self.connection.send_command(
            f"show running-config interface {interface}",
            read_timeout=30
        )

        pattern = (
            rf"(?im)^\s*description\s+"
            rf"{re.escape(description)}\s*$"
        )

        if not re.search(pattern, verification):
            raise RuntimeError(
                f"Description verification failed:\n{verification}"
            )

        return (
            f"Interface description updated successfully.\n"
            f"INTERFACE: {interface}\n"
            f"DESCRIPTION: {description}\n\n"
            f"{output}\n\n"
            f"VERIFICATION:\n{verification}"
        )

    def update_interface_state(self, interface, state):
        """Shutdown or enable an interface."""

        self._require_connection()

        interface = self._validate_interface(interface)
        state = str(state).strip().lower()

        if state not in ("shutdown", "no shutdown"):
            raise ValueError(
                "State must be 'shutdown' or 'no shutdown'."
            )

        commands = [
            f"interface {interface}",
            state
        ]

        output = self._apply_config(commands)

        verification = self.connection.send_command(
            "show ip interface brief",
            read_timeout=30
        )

        matching_lines = [
            line for line in verification.splitlines()
            if re.match(
                rf"^\s*{re.escape(interface)}\s+",
                line,
                re.IGNORECASE
            )
        ]

        if not matching_lines:
            raise RuntimeError(
                f"Could not find {interface} in interface output."
            )

        result = matching_lines[0]

        if state == "shutdown":
            if "administratively down" not in result.lower():
                raise RuntimeError(
                    f"Shutdown verification failed:\n{result}"
                )

        else:
            if "administratively down" in result.lower():
                raise RuntimeError(
                    f"No shutdown verification failed:\n{result}"
                )

        return (
            f"Interface state updated successfully.\n"
            f"INTERFACE: {interface}\n"
            f"COMMAND: {state}\n\n"
            f"{output}\n\n"
            f"VERIFICATION:\n{result}"
        )

    # =====================================================
    # DELETE OPERATIONS
    # =====================================================

    def delete_loopback(self, loopback_id):
        """Delete a Loopback interface."""

        self._require_connection()

        loopback_id = self._validate_loopback_id(loopback_id)

        interface = f"Loopback{loopback_id}"

        existing = self.verify_interface(interface)

        if not existing.strip():
            raise ValueError(
                f"{interface} does not exist."
            )

        output = self._apply_config([
            f"no interface {interface}"
        ])

        verification = self.verify_interface(interface)

        if verification.strip():
            raise RuntimeError(
                f"{interface} still exists after deletion:\n"
                f"{verification}"
            )

        return (
            f"{interface} deleted successfully.\n\n"
            f"{output}\n\n"
            f"VERIFICATION:\n"
            f"Interface no longer appears in the interface listing."
        )

    def delete_vlan(self, vlan_id):
        """Delete a VLAN from the switch."""

        self._require_connection()

        vlan_id = self._validate_vlan_id(vlan_id)

        existing = self.verify_vlan(vlan_id)

        if not re.search(
            rf"(?im)^\s*{vlan_id}\s+",
            existing
        ):
            raise ValueError(
                f"VLAN {vlan_id} does not exist."
            )

        output = self._apply_config([
            f"no vlan {vlan_id}"
        ])

        # Verify by checking the full VLAN database
        verification = self.connection.send_command(
            "show vlan brief",
            read_timeout=30
        )

        vlan_still_exists = re.search(
            rf"(?im)^\s*{vlan_id}\s+",
            verification
        )

        if vlan_still_exists:
            raise RuntimeError(
                f"VLAN {vlan_id} still exists after deletion:\n"
                f"{verification}"
            )

        return (
            f"VLAN {vlan_id} deleted successfully.\n\n"
            f"{output}\n\n"
            f"VERIFICATION:\n"
            f"VLAN {vlan_id} no longer appears in the VLAN database."
        )

    # =====================================================
    # VERIFICATION HELPERS
    # =====================================================

    def verify_interface(self, interface):
        """Check whether a specific interface exists."""

        self._require_connection()

        interface = self._validate_interface(interface)

        output = self.connection.send_command(
            "show ip interface brief",
            read_timeout=30
        )

        matching_lines = [
            line for line in output.splitlines()
            if re.match(
                rf"^\s*{re.escape(interface)}\s+",
                line,
                re.IGNORECASE
            )
        ]

        result = "\n".join(matching_lines)

        print(f"\n--- VERIFYING {interface} ---")

        if result:
            print(result)
        else:
            print("Interface not found.")

        return result

    def verify_vlan(self, vlan_id):
        """Check whether a VLAN exists."""

        self._require_connection()

        vlan_id = self._validate_vlan_id(vlan_id)

        output = self.connection.send_command(
            "show vlan brief",
            read_timeout=30
        )

        matching_lines = [
            line for line in output.splitlines()
            if re.match(
                rf"^\s*{vlan_id}\s+",
                line
            )
        ]

        result = "\n".join(matching_lines)

        print(f"\n--- VERIFYING VLAN {vlan_id} ---")

        if result:
            print(result)
        else:
            print("VLAN not found.")

        return result
