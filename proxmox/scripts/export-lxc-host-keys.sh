#!/usr/bin/env bash
# Run on each trusted Proxmox node. Only public host keys go to stdout.
set -euo pipefail
command -v pct >/dev/null || { echo 'Run on a Proxmox node' >&2; exit 1; }
while read -r id; do
  name=$(pct exec "$id" -- hostname -s </dev/null) || continue
  key=$(pct exec "$id" -- cat /etc/ssh/ssh_host_ed25519_key.pub </dev/null) || continue
  if [[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9-]*$ && $key =~ ^ssh-ed25519[[:space:]]+([a-zA-Z0-9+/=]+) ]]; then
    printf '%s ssh-ed25519 %s\n' "$name" "${BASH_REMATCH[1]}"
  else
    echo "Skipped invalid hostname or key for CT $id" >&2
  fi
done < <(pct list | awk '$2 == "running" {print $1}')
