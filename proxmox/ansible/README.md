# Proxmox Ansible

## Quick reference

From the repository root, enter the Ansible directory and activate the virtual
environment once per shell. For a fresh checkout, start with [Setup](#setup).

```bash
cd proxmox/ansible
source .venv/bin/activate
```

**Run one command at a time.** Choose the task below, preview it with
`--check`, then run the matching apply command. A plain `ansible-playbook site.yml`
runs Alloy and Prometheus. Homepage, AdGuard and Traefik require explicit tags.

| Task | Where to edit |
| --- | --- |
| Hosts and DNS aliases | [Inventory](inventory/hosts.yml) |
| Private addresses | `inventory/group_vars/all/ips.yml` |
| Alloy | [Group settings](inventory/group_vars/alloy_hosts.yml) and [host overrides](inventory/host_vars/) |
| Prometheus | [Scrape targets](inventory/group_vars/prometheus_lxc.yml) |
| AdGuard | [DNS settings](inventory/group_vars/all/adguard.yml) and local `secrets.yml` |
| Homepage | [Dashboard files](roles/homepage/files/) and `inventory/group_vars/all/homepage_secrets.yml` |
| Traefik | [Static config](roles/traefik/templates/traefik.yaml) and [service routes](roles/traefik/templates/conf.d/) |

### Homepage LXC

The existing Homepage installation must read `/opt/homepage/config`.
The role backs up changes to `settings.yaml` and `widgets.yaml`. It renders
`services.yaml` with mode `0600` and disables backups and diffs for that file
because it can contain credentials. Set `homepage_config_owner` in
`inventory/host_vars/homepage.yml` to the Homepage service user if it runs
as a user other than root. The role leaves the service running.
Allow `homepage.rubberduckops.com` in the service's `HOMEPAGE_ALLOWED_HOSTS`
if host validation rejects the Traefik URL.

```bash
ansible-playbook site.yml --limit homepage --tags homepage --check
ansible-playbook site.yml --limit homepage --tags homepage
```

#### Service widgets

Traefik and Prometheus use their existing HTTPS routes by default.
For the other [Homepage widgets](https://gethomepage.dev/widgets/services/),
create the Git-ignored file beside `ips.yml`. Ansible loads it as inventory variables for all hosts.

```bash
(cd inventory/group_vars/all && umask 077 && cp -n homepage_secrets.yml.example homepage_secrets.yml)
```

Fill in the entries you want and rerun the Homepage deployment above.
Leave unused entries blank or remove them. Keep this file available for
each deployment. Without it, the role reverts to the two default widgets.
Use dedicated read-only credentials where available. Dashboard viewers
can see widget data, including personal fitness metrics if enabled.

- For [PatchMon](https://patchmon.net/docs/patchmon-api-integrations-guide#gethomepage-dashboard-card),
  enter the raw API key and secret under `homepage_widgets.patchmon` as
  `api_key` and `api_secret`. Ansible encodes both for the Basic auth header.
- For Lab, Ducky02 and PBS, enter the API token ID as `username` and the
  token secret as `password`. Verify the PVE node names against Proxmox.
- Set Portainer's `env` to the environment ID and Uptime Kuma's `slug` to
  the public status page name following `/status/`.
- Use API keys or tokens for Portainer, Authentik, Home Assistant, Mealie
  and SparkyFitness. Other username/password pairs use service logins.
- The defaults assume Grafana newer than 10.4, Authentik 2025.8 or later
  and Mealie v2. Add `version: 1` to the relevant mapping for older releases.

### Check inventory and connectivity

```bash
ansible-inventory --graph
ansible-playbook site.yml --list-tags
ansible-playbook site.yml --syntax-check
ansible alloy_lxc -m ping
ansible localhost -m debug -a var=adguard_hosts
```

### Preview changes

```bash
# Alloy on all managed LXCs
ansible-playbook site.yml --limit alloy_lxc --tags alloy --check

# Dev VM only, run locally on dev-vm
ansible-playbook site.yml --limit dev --tags alloy --check

# All Alloy hosts including dev-vm
ansible-playbook site.yml --limit alloy_hosts --tags alloy --check

# Alloy on one host
ansible-playbook site.yml --limit grafana --tags alloy --check

# Prometheus scrape configuration only
ansible-playbook site.yml --limit prometheus_lxc --tags prometheus --check

# AdGuard DNS rewrites only
ansible-playbook site.yml --limit localhost --tags adguard -e @secrets.yml --check

# Traefik static configuration and service routes only
ansible-playbook site.yml --limit traefik --tags traefik --check
```

### Apply changes

```bash
# Alloy on all managed LXCs
ansible-playbook site.yml --limit alloy_lxc --tags alloy

# Dev VM only, run locally on dev-vm
ansible-playbook site.yml --limit dev --tags alloy

# All Alloy hosts including dev-vm
ansible-playbook site.yml --limit alloy_hosts --tags alloy

# Alloy on one host
ansible-playbook site.yml --limit grafana --tags alloy

# Prometheus scrape configuration only
ansible-playbook site.yml --limit prometheus_lxc --tags prometheus

# AdGuard DNS rewrites only
ansible-playbook site.yml --limit localhost --tags adguard -e @secrets.yml

# Traefik static configuration and service routes only
ansible-playbook site.yml --limit traefik --tags traefik
```

For a subset of Alloy hosts, replace `--limit grafana` with
`--limit grafana,loki,tempo`. To skip a host, use `--limit 'alloy_lxc:!n8n'`.
Keep `--tags alloy` when targeting a host that also runs another role.

### Verify the deployment

Repeat the matching preview and check for `changed=0`, `unreachable=0` and
`failed=0`. For service status or a DNS lookup from the controller, run the relevant command below.

```bash
ansible alloy_lxc -m command -a 'systemctl is-active alloy'
ansible prometheus_lxc -m command -a 'systemctl is-active prometheus'
ansible traefik -m command -a 'systemctl is-active traefik'
getent hosts traefik.home.arpa
```

## Setup

Requires uv and SSH access with privilege escalation on target hosts.
Start at the repository root.

```sh
cd proxmox/ansible
uv venv --python 3.13 .venv
uv pip install -r requirements.txt
source .venv/bin/activate
```

Edit `inventory/hosts.yml`, `inventory/group_vars/`, and `inventory/host_vars/`.
Keep private overrides in ignored `secrets.yml`.
Operating details: **Hermes vault → Development → Homelab**.

## Shared IPv4 addresses

Check for invalid addresses, repeated YAML keys and duplicate IPs before deployment.

```bash
.venv/bin/python tests/check_ips.py
```

Ansible loads `inventory/group_vars/all/ips.yml` for every inventory host.
Reference entries in any role or host variable with `{{ homelab_ips.grafana }}`.
SSH uses the inventory name for host key verification and connects directly
to the mapped IPv4 address. Without an address, configure DNS or an SSH alias.
The file is Git-ignored. Back it up
privately and commit only the blank `ips.yml.example`, which Ansible skips.

On a fresh checkout, restore the private file or create it and fill in the
addresses under `homelab_ips` before deploying Traefik.

```sh
cp -n inventory/group_vars/all/ips.yml.example inventory/group_vars/all/ips.yml
chmod 600 inventory/group_vars/all/ips.yml
```

## Manage hosts

Edit `inventory/hosts.yml` and put each new host in one group under `homelab`:

| Group | AdGuard DNS | Alloy |
| --- | --- | --- |
| `alloy_vm` | Yes | Install and configure on VMs |
| `dns_only` | Yes | No |
| `alloy_lxc` | Yes | Install and configure on Debian/Ubuntu |

Move the entire host entry between groups to change management. Moving out
of Alloy stops future deployments and leaves the installed agent running.
Keep additional role memberships such as `prometheus_lxc` separate.

For example, under `alloy_lxc.hosts`:

```yaml
my-app:
  dns_aliases: [app]
```

Set `my_app` under `homelab_ips` in the private file and add the blank key
to the example. Hyphens become underscores. Use `ip_key` to override this
mapping or `dns_enabled: false` to skip DNS. Put service-specific settings
in `inventory/host_vars/my-app.yml`.

Preview the inventory, publish DNS using the [AdGuard commands above](#preview-changes), then
check and apply Alloy for just that host. SSH access must already work.

```sh
source .venv/bin/activate
ansible-inventory --graph
ansible localhost -m debug -a var=adguard_hosts
ansible-playbook site.yml --tags alloy --limit my-app --check
ansible-playbook site.yml --tags alloy --limit my-app
```

Use `--limit alloy_hosts` for LXCs and VMs, or `--limit alloy_lxc` for containers only. Hermes uses `homelab_ips.tempo` on HTTP port 4318. To override it, set
`hermes_tempo_otlp_http_endpoint` in `secrets.yml` and pass `-e @secrets.yml`.
On a first installation, check mode skips installation and validation.

## Tests

```sh
.venv/bin/ansible-playbook site.yml --syntax-check
.venv/bin/python -m unittest discover -s tests -v
```

The regression tests render real inventory locally and check Hermes telemetry
routing, opt-in behavior, and existing Docker OTLP behavior. They require no SSH
or running services; they do not run the Alloy binary validator.

## Prometheus

Prometheus and `promtool` must already be installed. Edit the scrape targets
in `inventory/group_vars/prometheus_lxc.yml`. The role checks the rendered
configuration with `promtool` before replacing the live file and saves a backup
when it changes.

## Traefik

Run the opt-in Traefik role with `--tags traefik` from `proxmox/ansible`. It targets the existing
`traefik` inventory host. It assumes the `traefik` service reads
`/etc/traefik/traefik.yaml`. Override `traefik_dir` or `traefik_service` in
`inventory/host_vars/traefik.yml` if needed.

The role expects CrowdSec and crowdsec-firewall-bouncer to be installed by the
Proxmox helper with local API credentials already configured. Port 8080 on
loopback belongs to CrowdSec. The dashboard uses HTTPS on port 443.
The role installs crowdsecurity/traefik and manages /etc/crowdsec/acquis.d/traefik.yaml.
Run `cscli metrics show acquisition` and `cscli bouncers list` on the LXC
to check parsing and recent firewall decision pulls.

Commit the templates under `roles/traefik/templates/`. Keep Cloudflare
credentials and SSL files on the VM.

To add a service, create `roles/traefik/templates/conf.d/my_app.yaml`. Reuse a host key
or add `my_app` to both address files, leaving the example value blank.
Quote template strings, for example `url: "http://{{ homelab_ips.my_app }}:8080"`.
Changing `homelab_ips.docker` affects API health, Homebridge, Minecraft, Portainer,
Sparky Fitness and Uptime Kuma. Give a service its own key if it moves.

Keep the file provider watching `/etc/traefik/conf.d/`. Avoid sharing
`--diff` output because it can contain private addresses.

The playbook checks YAML structure before copying files. It does not validate
Traefik-specific routing rules. Traefik watches changes to top-level `.yaml`
and `.yml` files in `conf.d`. Removing or renaming a local file leaves its old
remote copy in place. Remove retired files on the VM explicitly. Changing the
static file creates a remote backup and restarts Traefik on apply.

## AdGuard Home DNS rewrites

The controller calls `https://adguard.rubberduckops.com` directly. Use
`--limit localhost` to avoid gathering facts over SSH on other hosts.
Set `adguard_username` and `adguard_password` in Git-ignored `secrets.yml`.
On a new checkout, copy `secrets.example.yml` if needed and run
`chmod 600 secrets.yml`. Keep existing secrets intact.

The `adguard_applications` mapping in `inventory/group_vars/all/adguard.yml`
routes `*.rubberduckops.com` and `adguard.rubberduckops.com` to
`homelab_ips.traefik`. The separate `adguard.home.arpa` record points directly
to the DNS server. After a network move, make sure the controller can reach
the dashboard through Traefik before using the API.

Infrastructure DNS labels come from `inventory/hosts.yml`. For example, `ip_key: postgres` on `postgresql` manages
`postgresql.home.arpa` using the address stored under `postgres`.
The role reports and skips names with missing IP keys. Uncomment pending
keys in `ips.yml` and supply their IPv4 addresses to enable them. Blank or
invalid values fail validation. The label `dev` uses `homelab_ips.dev`. Reserve the
VM's DHCP address to keep this record stable.

Each configured name is authoritative, including previously manual IPv4 records.
The role stops on multiple answers, disabled records or non-IPv4 answers for
managed names. Removing a name from the mapping leaves its DNS record intact.

The preview reads the live rewrite list. Apply creates missing entries and
updates changed addresses. Run the preview again to confirm zero changes.
Clients need the `home.arpa` search domain for short names such as `ssh traefik`.

## CrowdSec dashboard

Alloy scrapes CrowdSec on the Traefik LXC over loopback. Grafana uses the
existing Prometheus data source (UID `ffttiufocx14we`). Edit
`roles/grafana/files/crowdsec.json` to change the dashboard in Security.
Changing the dashboard provider restarts Grafana. Dashboard JSON updates
are picked up automatically.

```sh
ansible-playbook site.yml --limit traefik --tags alloy
ansible-playbook site.yml --limit grafana --tags grafana
```
