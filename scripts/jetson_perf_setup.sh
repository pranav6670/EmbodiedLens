#!/usr/bin/env bash
# Host performance configuration (spec 2026-08-28-host-perf-design.md).
# Idempotent. Run ON THE JETSON, as your user (sudo used inside):
#
#   ./jetson_perf_setup.sh apply    # install everything, then reboot
#   ./jetson_perf_setup.sh verify   # PASS/FAIL per item (run after reboot)
#
# Reversals (documented per spec):
#   GUI back:        sudo systemctl set-default graphical.target
#   updates again:   sudo apt-mark unhold 'nvidia-l4t-*'; sudo systemctl enable --now apt-daily.timer apt-daily-upgrade.timer
#   fan to quiet:    edit /etc/nvfancontrol.conf FAN_PROFILE back to quiet
#
# MEASURE BEFORE APPLYING (paired plan): RTT n>=100, 60 s detect bench,
# 60 s idle tegrastats — repeat all three after reboot; freeze both sets.
set -euo pipefail

apply() {
  echo "== embodiedlens host-perf apply =="

  # 1. jetson_clocks + fan at boot (oneshot, after multi-user)
  sudo tee /etc/systemd/system/embodiedlens-perf.service >/dev/null <<'UNIT'
[Unit]
Description=EmbodiedLens host performance posture (jetson_clocks)
After=multi-user.target nvpmodel.service
[Service]
Type=oneshot
ExecStart=/usr/bin/jetson_clocks
RemainAfterExit=yes
[Install]
WantedBy=multi-user.target
UNIT
  sudo systemctl daemon-reload
  sudo systemctl enable embodiedlens-perf.service

  # 2. WiFi power-save off, the persistent way (NetworkManager conf)
  sudo tee /etc/NetworkManager/conf.d/99-embodiedlens-wifi.conf >/dev/null <<'CONF'
[connection]
# 2 = disable powersave (spec: prime suspect for 300-570 ms LAN RTT)
wifi.powersave = 2
CONF

  # 3. USB autosuspend off (robot serial + camera live on USB)
  sudo tee /etc/udev/rules.d/99-embodiedlens-usb-power.rules >/dev/null <<'RULE'
ACTION=="add", SUBSYSTEM=="usb", TEST=="power/control", ATTR{power/control}="on"
RULE

  # 4. headless boot (GNOME returns ~0.5-1 GB on the 8 GB board)
  sudo systemctl set-default multi-user.target

  # 5. no surprise updates
  sudo systemctl disable --now apt-daily.timer apt-daily-upgrade.timer 2>/dev/null || true
  sudo systemctl disable --now unattended-upgrades 2>/dev/null || true
  sudo apt-mark hold 'nvidia-l4t-*' >/dev/null 2>&1 || true

  # 6. fan profile cool + bluetooth off
  if [ -f /etc/nvfancontrol.conf ]; then
    sudo sed -i 's/FAN_DEFAULT_PROFILE.*/FAN_DEFAULT_PROFILE cool/' /etc/nvfancontrol.conf
    sudo rm -f /var/lib/nvfancontrol/status && sudo systemctl restart nvfancontrol || true
  fi
  sudo systemctl disable --now bluetooth.service 2>/dev/null || true

  echo "== applied. REBOOT, then: $0 verify =="
}

check() { # name, command, expected-grep
  if eval "$2" 2>/dev/null | grep -q "$3"; then echo "PASS  $1"
  else echo "FAIL  $1   (checked: $2 ~ $3)"; FAILED=1; fi
}

verify() {
  echo "== embodiedlens host-perf verify =="
  FAILED=0
  check "nvpmodel MAXN_SUPER"    "nvpmodel -q"                              "MAXN_SUPER"
  check "perf unit enabled"      "systemctl is-enabled embodiedlens-perf"   "enabled"
  check "perf unit ran"          "systemctl is-active embodiedlens-perf"    "active"
  check "wifi powersave off"     "iw dev wlan0 get power_save"              "off"
  check "headless default"       "systemctl get-default"                    "multi-user.target"
  check "apt timer off"          "systemctl is-enabled apt-daily.timer"     "disabled\|masked"
  check "l4t packages held"      "apt-mark showhold"                        "nvidia-l4t"
  check "bluetooth off"          "systemctl is-enabled bluetooth"           "disabled\|masked"
  # USB: every present device should report power/control=on (adversarial 3)
  BAD=$(grep -L "^on$" /sys/bus/usb/devices/*/power/control 2>/dev/null | wc -l)
  if [ "$BAD" -eq 0 ]; then echo "PASS  usb autosuspend off (all devices)"
  else echo "FAIL  usb autosuspend: $BAD device(s) not 'on'"; FAILED=1; fi
  echo "RAM free: $(free -m | awk '/Mem:/{print $7}') MB available"
  exit $FAILED
}

case "${1:-}" in
  apply)  apply ;;
  verify) verify ;;
  *) echo "usage: $0 apply|verify"; exit 2 ;;
esac
