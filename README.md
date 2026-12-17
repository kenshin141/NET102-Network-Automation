# Automated Network CRUD Tool

This Python-based automation tool manages an EVE-NG enterprise network topology using Netmiko and SSHv2. It performs full CRUD (Create, Read, Update, Delete) operations across multiple Cisco devices.

## Prerequisites
- Python 3.8+
- Netmiko (`pip install netmiko`)
- PyYAML (`pip install pyyaml`)

## Setup
1. Ensure EVE-NG devices (R1, R2, SW1) are running and SSH is enabled.
2. Update the `devices.yaml` file with the correct management IPs and credentials.
3. Activate your virtual environment:
   - Windows: `.\venv\Scripts\activate`
   - Linux/Mac: `source venv/bin/activate`
4. Run the application:
   ```bash
   python main.py