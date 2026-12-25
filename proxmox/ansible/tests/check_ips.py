"""Check local inventory addresses without printing their values."""
from collections import defaultdict
from ipaddress import IPv4Address
from pathlib import Path
import sys

import yaml

path = Path(__file__).resolve().parents[1] / "inventory/group_vars/all/ips.yml"
root = yaml.compose(path.read_text())
if not isinstance(root, yaml.MappingNode) or len(root.value) != 1 or root.value[0][0].value != "homelab_ips":
    sys.exit("Expected one homelab_ips mapping")
entries = root.value[0][1]
if not isinstance(entries, yaml.MappingNode):
    sys.exit("homelab_ips must be a mapping")
keys = set()
addresses = defaultdict(list)
errors = []
for key, value in entries.value:
    name = key.value
    if name in keys:
        errors.append(f"Repeated key {name} on line {key.start_mark.line + 1}")
    keys.add(name)
    try:
        addresses[IPv4Address(value.value)].append(name)
    except ValueError:
        errors.append(f"Invalid IPv4 address for {name}")
for names in addresses.values():
    if len(names) > 1:
        errors.append("Shared IPv4 address for " + ", ".join(names))
if errors:
    sys.exit("\n".join(errors))
print(f"Verified {len(keys)} unique IPv4 addresses")
