
import re
import subprocess


def run_netsh(arguments):
    """Execute a Windows netsh WLAN command."""

    try:
        result = subprocess.run(
            ["netsh", "wlan", *arguments],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=20,
            check=False
        )
    except FileNotFoundError:
        raise RuntimeError("Windows netsh command not found.")
    except subprocess.TimeoutExpired:
        raise RuntimeError("Wi-Fi scan timed out.")

    if result.returncode != 0:
        raise RuntimeError(
            result.stderr.strip() or "Windows Wi-Fi command failed."
        )

    return result.stdout


def get_value(pattern, text, default=None):
    match = re.search(
        pattern,
        text,
        re.IGNORECASE | re.MULTILINE
    )
    return match.group(1).strip() if match else default


def get_wifi_interface_details():
    """Get detailed information about the active Wi-Fi interface."""

    output = run_netsh(["show", "interfaces"])

    interface = {
        "name": get_value(r"^\s*Name\s*:\s*(.*)$", output),
        "description": get_value(
            r"^\s*Description\s*:\s*(.*)$", output
        ),
        "state": get_value(r"^\s*State\s*:\s*(.*)$", output),
        "ssid": get_value(r"^\s*SSID\s*:\s*(.*)$", output),
        "bssid": get_value(r"^\s*AP BSSID\s*:\s*(.*)$", output),
        "band": get_value(r"^\s*Band\s*:\s*(.*)$", output),
        "channel": get_value(r"^\s*Channel\s*:\s*(\d+)", output),
        "radio_type": get_value(
            r"^\s*Radio type\s*:\s*(.*)$", output
        ),
        "authentication": get_value(
            r"^\s*Authentication\s*:\s*(.*)$", output
        ),
        "encryption": get_value(
            r"^\s*Cipher\s*:\s*(.*)$", output
        ),
        "receive_rate_mbps": get_value(
            r"^\s*Receive rate\s*\(Mbps\)\s*:\s*([\d.]+)",
            output
        ),
        "transmit_rate_mbps": get_value(
            r"^\s*Transmit rate\s*\(Mbps\)\s*:\s*([\d.]+)",
            output
        ),
        "signal": get_value(
            r"^\s*Signal\s*:\s*(\d+)\s*%", output
        ),
        "rssi_dbm": get_value(
            r"^\s*Rssi\s*:\s*(-?\d+)", output
        ),
        "network_type": get_value(
            r"^\s*Network type\s*:\s*(.*)$", output
        ),
        "connection_mode": get_value(
            r"^\s*Connection mode\s*:\s*(.*)$", output
        )
    }

    # Convert numeric fields to numbers.
    for field in ("channel", "signal", "rssi_dbm"):
        if interface[field] is not None:
            interface[field] = int(interface[field])

    for field in ("receive_rate_mbps", "transmit_rate_mbps"):
        if interface[field] is not None:
            interface[field] = float(interface[field])

    return interface


def scan_wifi_networks():
    """Discover nearby Wi-Fi networks and enrich the connected one."""

    output = run_netsh(
        ["show", "networks", "mode=bssid"]
    )

    interface = get_wifi_interface_details()

    sections = re.split(
        r"(?=^\s*SSID\s+\d+\s*:)",
        output,
        flags=re.IGNORECASE | re.MULTILINE
    )

    networks = []

    for section in sections:

        ssid = get_value(
            r"^\s*SSID\s+\d+\s*:\s*(.*)$",
            section
        )

        if ssid is None:
            continue

        authentication = get_value(
            r"^\s*Authentication\s*:\s*(.*)$",
            section,
            "Unknown"
        )

        encryption = get_value(
            r"^\s*Encryption\s*:\s*(.*)$",
            section,
            "Unknown"
        )

        network_type = get_value(
            r"^\s*Network type\s*:\s*(.*)$",
            section
        )

        bssid_matches = list(re.finditer(
            r"^\s*BSSID\s+\d+\s*:\s*(.*)$",
            section,
            re.IGNORECASE | re.MULTILINE
        ))

        access_points = []

        if not bssid_matches:
            access_points.append({
                "bssid": None,
                "signal": None,
                "radio_type": None,
                "channel": None
            })
        else:
            for index, match in enumerate(bssid_matches):
                start = match.end()
                end = (
                    bssid_matches[index + 1].start()
                    if index + 1 < len(bssid_matches)
                    else len(section)
                )

                details = section[start:end]

                signal = get_value(
                    r"^\s*Signal\s*:\s*(\d+)\s*%",
                    details
                )

                channel = get_value(
                    r"^\s*Channel\s*:\s*(\d+)",
                    details
                )

                access_points.append({
                    "bssid": match.group(1).strip(),
                    "signal": int(signal) if signal else None,
                    "radio_type": get_value(
                        r"^\s*Radio type\s*:\s*(.*)$",
                        details
                    ),
                    "channel": int(channel) if channel else None
                })

        for access_point in access_points:

            is_connected = (
                interface.get("state", "").lower() == "connected"
                and interface.get("ssid") == ssid
                and (
                    access_point["bssid"] is None
                    or access_point["bssid"].lower()
                    == (interface.get("bssid") or "").lower()
                )
            )

            network = {
                "ssid": ssid or "<Hidden SSID>",
                "bssid": access_point["bssid"],
                "network_type": network_type,
                "authentication": authentication,
                "encryption": encryption,
                "signal": access_point["signal"],
                "radio_type": access_point["radio_type"],
                "channel": access_point["channel"],
                "band": None,
                "rssi_dbm": None,
                "receive_rate_mbps": None,
                "transmit_rate_mbps": None,
                "is_connected": is_connected
            }

            # Enrich only the matching connected access point.
            if is_connected:
                network.update({
                    "bssid": interface.get("bssid") or network["bssid"],
                    "signal": (
                        interface.get("signal")
                        if interface.get("signal") is not None
                        else network["signal"]
                    ),
                    "radio_type": (
                        interface.get("radio_type")
                        or network["radio_type"]
                    ),
                    "channel": (
                        interface.get("channel")
                        if interface.get("channel") is not None
                        else network["channel"]
                    ),
                    "band": interface.get("band"),
                    "rssi_dbm": interface.get("rssi_dbm"),
                    "receive_rate_mbps": interface.get(
                        "receive_rate_mbps"
                    ),
                    "transmit_rate_mbps": interface.get(
                        "transmit_rate_mbps"
                    )
                })

            network["signal_quality"] = (
                "Excellent" if network["signal"] is not None
                and network["signal"] >= 80
                else "Good" if network["signal"] is not None
                and network["signal"] >= 60
                else "Fair" if network["signal"] is not None
                and network["signal"] >= 40
                else "Weak" if network["signal"] is not None
                else "Unknown"
            )

            networks.append(network)

    return networks
