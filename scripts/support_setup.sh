#!/bin/bash
# Remote-support login for the kids' PC: key-only, no password, hidden from the login screen, password-free sudo.
# Pair it with Tailscale (`tailscale up --accept-dns=false --hostname=<name>`) so it is reachable from anywhere.
# Usage (on the kids' PC, as an admin):  bash support_setup.sh "ssh-ed25519 AAAA... support-key"
set -euo pipefail
KEY="${1:?usage: support_setup.sh '<your ssh public key>'}"

id support >/dev/null 2>&1 || sudo useradd -m -s /bin/bash -c "Remote support" support
sudo passwd -l support >/dev/null                       # no password: SSH key only, no login at the screen
sudo install -d -m 700 -o support -g support /home/support/.ssh
echo "$KEY" | sudo tee /home/support/.ssh/authorized_keys >/dev/null
sudo chown support:support /home/support/.ssh/authorized_keys
sudo chmod 600 /home/support/.ssh/authorized_keys
echo "support ALL=(ALL) NOPASSWD:ALL" | sudo tee /etc/sudoers.d/91-support >/dev/null
sudo chmod 440 /etc/sudoers.d/91-support
sudo visudo -cf /etc/sudoers.d/91-support
# hide it from the login screen and the user switcher
sudo install -d /var/lib/AccountsService/users
printf "[User]\nSystemAccount=true\n" | sudo tee /var/lib/AccountsService/users/support >/dev/null

# SSH: keys only, no root. The child login stays in AllowUsers until the handover lock-down.
CHILD="${CHILD_USER:-$(id -un)}"
sudo tee /etc/ssh/sshd_config.d/50-kids-pc.conf >/dev/null <<EOF
# Kids' PC: reachable from anywhere over Tailscale, so SSH keys only. Drop $CHILD from AllowUsers at handover.
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
AllowUsers support $CHILD
EOF
sudo sshd -t
sudo systemctl reload ssh
sudo sshd -T | grep -E "^(passwordauthentication|permitrootlogin|allowusers) "
