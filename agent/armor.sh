#!/usr/bin/env bash
# Armor device check for Linux and macOS.
#
# The Armor console gives you the command that downloads this file, checks that it is the file
# Armor published, and runs it with your pairing code:
#
#   bash armor.sh ABCD-2345            check this device once, send the result to your Armor account
#   bash armor.sh ABCD-2345 --watch    and keep checking it once a day, and when you ask from the console
#   bash armor.sh --uninstall          stop watching and remove everything this script added
#
# What it does: reads settings and lists (updates, firewall, open ports, startup items, browser
# extensions, devices on your network...) and sends those facts to Armor, which explains them.
# What it never does: change a setting, read your files or passwords, or run anything the server
# sends. The server can only name checks from the list below.
#
# Works with bash 3.2 (macOS) and newer. Needs curl.
set -u
umask 077
HOME="${HOME:-$(eval echo ~)}"

VERSION='1.0.0'
API="${ARMOR_API:-https://armor-api.radiant-iraq.com}"
CONSOLE='https://armor.radiant-iraq.com/#devices'
CHECKS_KNOWN=' system updates protection firewall disk accounts remote ports startup browser network lan malware osquery containers server web '
LAN_PORTS='21 22 23 80 443 445 554 3389 5555 5900 7547 8000 8080 8291 8443 9100 34567 37777'

CODE=''; WATCH=0; YES=0; MODE='run'
while [ $# -gt 0 ]; do
  case "$1" in
    --watch) WATCH=1 ;;
    --yes|-y) YES=1 ;;
    --api) shift; API="${1:-$API}" ;;
    --poll) MODE='poll' ;;
    --uninstall) MODE='uninstall' ;;
    --help|-h) sed -n '2,16p' "$0"; exit 0 ;;
    -*) echo "Unknown option: $1" >&2; exit 64 ;;
    *) CODE="$1" ;;
  esac
  shift
done
API="${API%/}"

OS_KIND=''
case "$(uname -s)" in
  Linux) OS_KIND='linux' ;;
  Darwin) OS_KIND='mac' ;;
  *) echo 'Armor: this script is for Linux and macOS. On Windows, use the PowerShell command from the console.' >&2; exit 65 ;;
esac
IS_ROOT=0; [ "$(id -u)" = 0 ] && IS_ROOT=1
if [ "$IS_ROOT" = 1 ] && [ -z "${SUDO_USER:-}" ]; then HOME_DIR="$HOME"; elif [ -n "${SUDO_USER:-}" ]; then HOME_DIR="$(eval echo "~$SUDO_USER")"; else HOME_DIR="$HOME"; fi
if [ "$IS_ROOT" = 1 ]; then STATE_DIR='/var/lib/armor-helper'; else STATE_DIR="$HOME/.config/armor-helper"; fi
TMP="$(mktemp -d 2>/dev/null || mktemp -d -t armor)"
trap 'rm -rf "$TMP"' EXIT
QUIET=0; [ "$MODE" = poll ] && QUIET=1

say() { [ "$QUIET" = 1 ] || printf '%s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }

# Run a command with a time limit (macOS has no `timeout`).
run_to() {
  local t="$1"; shift
  if have timeout; then timeout "$t" "$@"
  elif have perl; then perl -e 'alarm shift; exec @ARGV or exit 127' "$t" "$@"
  else "$@"; fi
}

# ---------- JSON, by hand: no jq or python on a stock Mac ----------

clean_text() {
  # Valid UTF-8 only, no control characters, at most $1 characters.
  local max="${1:-200}"
  if have iconv; then iconv -c -f UTF-8 -t UTF-8 2>/dev/null; else cat; fi | tr '\000-\037\177' ' ' | cut -c "1-$max"
}
js() { # a JSON string
  printf '"%s"' "$(printf '%s' "${1:-}" | clean_text "${2:-200}" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"
}
jb() { # true / false / null from "1" / "0" / anything else
  case "${1:-}" in 1|true|yes) printf 'true' ;; 0|false|no) printf 'false' ;; *) printf 'null' ;; esac
}
jn() { # a number or null
  case "${1:-}" in ''|*[!0-9.-]*) printf 'null' ;; *) printf '%s' "$1" ;; esac
}
jlines() { # stdin lines -> JSON array of strings (at most $1)
  local max="${1:-100}" first=1 line n=0
  printf '['
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    n=$((n + 1)); [ "$n" -gt "$max" ] && break
    [ "$first" = 1 ] || printf ','
    first=0; js "$line" 120
  done
  printf ']'
}
# Pull a value from JSON text (good enough for flat fields in server answers).
jget() { sed -n "s/.*\"$1\"[[:space:]]*:[[:space:]]*\"\\([^\"]*\\)\".*/\\1/p" | head -n 1; }
jgetraw() { sed -n "s/.*\"$1\"[[:space:]]*:[[:space:]]*\\([^,}\"]*\\).*/\\1/p" | head -n 1; }

http() { # METHOD PATH [BODY_FILE] -> body on stdout, status in $TMP/status
  local method="$1" path="$2" data="${3:-}" hdr=()
  [ -n "${TOKEN:-}" ] && hdr=(-H "Authorization: Bearer $TOKEN")
  if [ -n "$data" ]; then
    curl -sS --max-time 120 -X "$method" "${hdr[@]+"${hdr[@]}"}" -H 'Content-Type: application/json' --data-binary "@$data" -o "$TMP/body" -w '%{http_code}' "$API$path" >"$TMP/status" 2>"$TMP/curlerr"
  else
    curl -sS --max-time 60 -X "$method" "${hdr[@]+"${hdr[@]}"}" -o "$TMP/body" -w '%{http_code}' "$API$path" >"$TMP/status" 2>"$TMP/curlerr"
  fi
  cat "$TMP/body" 2>/dev/null
}

# ---------- the checks: each prints one JSON object ----------

days_since() { # epoch seconds -> whole days ago
  local then="$1" now; now="$(date +%s)"
  [ -n "$then" ] && [ "$then" -gt 0 ] 2>/dev/null && echo $(( (now - then) / 86400 ))
}
to_epoch() { # a date like 2026-12-01 or "2026-12-01 10:00:00"
  if date -d "$1" +%s >/dev/null 2>&1; then date -d "$1" +%s
  else date -j -f '%Y-%m-%d' "${1%% *}" +%s 2>/dev/null; fi
}

check_system() {
  local name version build up
  if [ "$OS_KIND" = mac ]; then
    name="$(sw_vers -productName 2>/dev/null) $(sw_vers -productVersion 2>/dev/null)"; version="$(sw_vers -productVersion 2>/dev/null)"; build="$(sw_vers -buildVersion 2>/dev/null)"
    up="$(sysctl -n kern.boottime 2>/dev/null | sed -n 's/.*sec = \([0-9]*\).*/\1/p')"
  else
    name="$( (. /etc/os-release 2>/dev/null && echo "${PRETTY_NAME:-Linux}") )"; version="$(uname -r)"; build=''
    up="$(( $(date +%s) - $(cut -d. -f1 /proc/uptime 2>/dev/null || echo 0) ))"
  fi
  printf '{"name":%s,"version":%s,"build":%s,"arch":%s,"host":%s,"kernel":%s,"uptime_days":%s}' \
    "$(js "$name")" "$(js "$version")" "$(js "$build")" "$(js "$(uname -m)")" "$(js "$(hostname 2>/dev/null)")" "$(js "$(uname -r)")" "$(jn "$(days_since "$up")")"
}

check_updates() {
  local days='' pending='' security='' auto='' reboot=''
  if [ "$OS_KIND" = mac ]; then
    local last; last="$(softwareupdate --history 2>/dev/null | grep -Eo '[0-9]{2}/[0-9]{2}/[0-9]{4}' | awk -F/ '{print $3"-"$1"-"$2}' | sort | tail -n 1)"
    [ -n "$last" ] && days="$(days_since "$(to_epoch "$last")")"
    local list; list="$(run_to 90 softwareupdate -l 2>&1)"
    if printf '%s' "$list" | grep -q 'Label:'; then pending="$(printf '%s\n' "$list" | grep -c 'Label:')"; security="$(printf '%s\n' "$list" | grep 'Label:' | grep -ci 'security\|macos')"
    elif printf '%s' "$list" | grep -qi 'No new software'; then pending=0; security=0; fi
    case "$(defaults read /Library/Preferences/com.apple.SoftwareUpdate AutomaticallyInstallMacOSUpdates 2>/dev/null)" in 1) auto=1 ;; 0) auto=0 ;; esac
  elif have dpkg; then
    local last; last="$(cat /var/log/dpkg.log /var/log/dpkg.log.1 2>/dev/null | grep -E ' (upgrade|install) ' | awk '{print $1}' | sort | tail -n 1)"
    [ -n "$last" ] && days="$(days_since "$(to_epoch "$last")")"
    if have apt-get; then
      local sim; sim="$(run_to 60 apt-get -s -o Debug::NoLocking=1 upgrade 2>/dev/null | grep '^Inst ')"
      pending="$(printf '%s' "$sim" | grep -c '^Inst ' || true)"; security="$(printf '%s' "$sim" | grep -ci 'security' || true)"
    fi
    grep -qs 'Unattended-Upgrade "1"' /etc/apt/apt.conf.d/20auto-upgrades /etc/apt/apt.conf.d/50unattended-upgrades && auto=1 || auto=0
    [ -f /var/run/reboot-required ] && reboot=1 || reboot=0
  elif have rpm; then
    local last; last="$(rpm -qa --last 2>/dev/null | head -n 1 | sed 's/^[^ ]* *//')"
    [ -n "$last" ] && days="$(days_since "$(date -d "$last" +%s 2>/dev/null)")"
    if have dnf; then security="$(run_to 90 dnf -q updateinfo list --security 2>/dev/null | grep -c . || true)"; fi
    systemctl is-enabled dnf-automatic.timer >/dev/null 2>&1 && auto=1 || auto=0
  fi
  printf '{"days_since_update":%s,"pending":%s,"pending_security":%s,"auto":%s,"reboot_needed":%s}' "$(jn "$days")" "$(jn "$pending")" "$(jn "$security")" "$(jb "$auto")" "$(jb "$reboot")"
}

check_protection() {
  if [ "$OS_KIND" = mac ]; then
    local gk='' sip='' xp
    spctl --status 2>/dev/null | grep -q 'enabled' && gk=1 || { spctl --status 2>/dev/null | grep -q 'disabled' && gk=0; }
    csrutil status 2>/dev/null | grep -q 'enabled' && sip=1 || { csrutil status 2>/dev/null | grep -q 'disabled' && sip=0; }
    xp="$(defaults read /Library/Apple/System/Library/CoreServices/XProtect.bundle/Contents/Info CFBundleShortVersionString 2>/dev/null)"
    printf '{"gatekeeper":%s,"sip":%s,"xprotect":%s,"av":[]}' "$(jb "$gk")" "$(jb "$sip")" "$(js "$xp")"
  else
    local av='[]'
    if have clamscan || have clamdscan; then av="[{\"name\":\"ClamAV\",\"on\":$(jb "$(pgrep -x clamd >/dev/null 2>&1 && echo 1 || echo 0)")}]"; fi
    printf '{"av":%s}' "$av"
  fi
}

check_firewall() {
  local on=''
  if [ "$OS_KIND" = mac ]; then
    local st; st="$(/usr/libexec/ApplicationFirewall/socketfilterfw --getglobalstate 2>/dev/null)"
    case "$st" in *enabled*) on=1 ;; *disabled*) on=0 ;; esac
  else
    if [ "$IS_ROOT" = 1 ] && have ufw; then ufw status 2>/dev/null | grep -q 'Status: active' && on=1 || on=0
    elif systemctl is-active firewalld >/dev/null 2>&1; then on=1
    elif [ "$IS_ROOT" = 1 ] && have nft; then [ "$(nft list ruleset 2>/dev/null | grep -c 'drop\|reject')" -gt 0 ] && on=1 || on=0
    fi
  fi
  printf '{"on":%s}' "$(jb "$on")"
}

check_disk() {
  local enc=''
  if [ "$OS_KIND" = mac ]; then
    case "$(fdesetup status 2>/dev/null)" in *'is On'*) enc=1 ;; *'is Off'*) enc=0 ;; esac
  elif have lsblk && have findmnt; then
    local src; src="$(findmnt -no SOURCE / 2>/dev/null)"
    if [ -n "$src" ]; then lsblk -nrso TYPE "$src" 2>/dev/null | grep -q crypt && enc=1 || enc=0; fi
  fi
  printf '{"encrypted":%s}' "$(jb "$enc")"
}

sshd_opt() { # first setting wins in sshd_config
  cat /etc/ssh/sshd_config.d/*.conf /etc/ssh/sshd_config 2>/dev/null | grep -i "^[[:space:]]*$1[[:space:]]" | head -n 1 | awk '{print tolower($2)}'
}

check_accounts() {
  local admins nopw='[]' uid0 auto='' guest='' rootssh='' sshpw=''
  if [ "$OS_KIND" = mac ]; then
    admins="$(dscl . -read /Groups/admin GroupMembership 2>/dev/null | cut -d: -f2- | tr ' ' '\n' | grep -v '^root$' | jlines 30)"
    defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser >/dev/null 2>&1 && auto=1 || auto=0
    case "$(defaults read /Library/Preferences/com.apple.loginwindow GuestEnabled 2>/dev/null)" in 1) guest=1 ;; 0) guest=0 ;; esac
    uid0='[]'
  else
    admins="$(getent group sudo wheel admin 2>/dev/null | cut -d: -f4 | tr ',' '\n' | sort -u | jlines 30)"
    uid0="$(awk -F: '$3==0{print $1}' /etc/passwd | jlines 10)"
    [ "$IS_ROOT" = 1 ] && nopw="$(awk -F: '$2==""{print $1}' /etc/shadow 2>/dev/null | jlines 20)"
    grep -qsiE '^[[:space:]]*AutomaticLoginEnable[[:space:]]*=[[:space:]]*true' /etc/gdm3/custom.conf /etc/gdm/custom.conf && auto=1
    grep -qsE '^[[:space:]]*autologin-user=.+' /etc/lightdm/lightdm.conf /etc/lightdm/lightdm.conf.d/*.conf && auto=1
    [ -z "$auto" ] && auto=0
    if [ -f /etc/ssh/sshd_config ]; then
      case "$(sshd_opt PermitRootLogin)" in yes) rootssh=1 ;; *) rootssh=0 ;; esac
      case "$(sshd_opt PasswordAuthentication)" in no) sshpw=0 ;; *) sshpw=1 ;; esac
    fi
  fi
  printf '{"admins":%s,"no_password":%s,"uid0":%s,"autologin":%s,"guest":%s,"root_ssh":%s,"ssh_password":%s}' "$admins" "$nopw" "$uid0" "$(jb "$auto")" "$(jb "$guest")" "$(jb "$rootssh")" "$(jb "$sshpw")"
}

REMOTE_RE='anydesk|teamviewer|rustdesk|ultraviewer|ammyy|supremo|splashtop|remoteutilities|getscreen|logmein|aeroadmin|screenconnect|connectwise|dwservice|parsec|x11vnc|vino-server|realvnc|tightvnc'
check_remote() {
  local ssh='' screen='' tools
  # parsecd and parsec-fbf are macOS's own Siri Suggestions services, not the Parsec remote desktop.
  tools="$( { ps -A -o comm= 2>/dev/null | sed 's#.*/##'; ls /Applications 2>/dev/null; ls /opt /usr/share/applications 2>/dev/null; } | grep -iE "$REMOTE_RE" | grep -viE '^parsec(d|-fbf)$' | sed 's/\.app$//; s/\.desktop$//' | sort -fu | jlines 20)"
  if [ "$OS_KIND" = mac ]; then
    netstat -anv -p tcp 2>/dev/null | awk '$6=="LISTEN"{print $4}' | grep -qE '\.22$' && ssh=1 || ssh=0
    netstat -anv -p tcp 2>/dev/null | awk '$6=="LISTEN"{print $4}' | grep -qE '\.5900$' && screen=1 || screen=0
  else
    { systemctl is-active ssh >/dev/null 2>&1 || systemctl is-active sshd >/dev/null 2>&1 || pgrep -x sshd >/dev/null 2>&1; } && ssh=1 || ssh=0
  fi
  printf '{"ssh":%s,"screen_sharing":%s,"tools":%s}' "$(jb "$ssh")" "$(jb "$screen")" "$tools"
}

check_ports() {
  local first=1 addr port proc
  printf '{"listening":['
  if [ "$OS_KIND" = mac ]; then
    if [ "$IS_ROOT" = 1 ] && have lsof; then
      lsof -nP -iTCP -sTCP:LISTEN 2>/dev/null | awk 'NR>1{print $1, $9}' | while read -r proc addr; do
        port="${addr##*:}"; addr="${addr%:*}"
        [ "$first" = 1 ] || printf ','; first=0
        printf '{"port":%s,"addr":%s,"process":%s}' "$(jn "$port")" "$(js "$addr" 45)" "$(js "$proc" 60)"
      done
    else
      netstat -anv -p tcp 2>/dev/null | awk '$6=="LISTEN"{print $4}' | sort -u | while read -r addr; do
        port="${addr##*.}"; addr="${addr%.*}"; [ "$addr" = '*' ] && addr='0.0.0.0'
        [ "$first" = 1 ] || printf ','; first=0
        printf '{"port":%s,"addr":%s,"process":""}' "$(jn "$port")" "$(js "$addr" 45)"
      done
    fi
  elif have ss; then
    ss -H -ltnp 2>/dev/null | awk '{print $4, $6}' | sort -u | while read -r addr proc; do
      port="${addr##*:}"; addr="${addr%:*}"; addr="${addr#[}"; addr="${addr%]}"; [ "$addr" = '*' ] && addr='0.0.0.0'
      proc="$(printf '%s' "$proc" | sed -n 's/.*(("\([^"]*\)".*/\1/p')"
      [ "$first" = 1 ] || printf ','; first=0
      printf '{"port":%s,"addr":%s,"process":%s}' "$(jn "$port")" "$(js "$addr" 45)" "$(js "$proc" 60)"
    done
  elif [ -r /proc/net/tcp ]; then
    # No ss (minimal systems): the kernel's own table. No process names this way.
    awk 'function hex(h,  i,n,c){n=0; h=toupper(h); for(i=1;i<=length(h);i++){c=index("0123456789ABCDEF",substr(h,i,1))-1; n=n*16+c} return n}
      FNR>1 && $4=="0A" { split($2,a,":"); ip=a[1]; port=hex(a[2])
        if (length(ip)==8) addr=hex(substr(ip,7,2))"."hex(substr(ip,5,2))"."hex(substr(ip,3,2))"."hex(substr(ip,1,2))
        else if (ip ~ /^0+$/) addr="::"; else if (ip=="00000000000000000000000001000000") addr="::1"; else if (ip ~ /^0000000000000000FFFF0000/) addr=hex(substr(ip,31,2))"."hex(substr(ip,29,2))"."hex(substr(ip,27,2))"."hex(substr(ip,25,2)); else addr="ipv6"
        print port, addr }' /proc/net/tcp /proc/net/tcp6 2>/dev/null | sort -u | while read -r port addr; do
      [ "$first" = 1 ] || printf ','; first=0
      printf '{"port":%s,"addr":%s,"process":""}' "$(jn "$port")" "$(js "$addr" 45)"
    done
  fi
  printf ']}'
}

check_startup() {
  printf '{"items":['
  {
    if [ "$OS_KIND" = mac ]; then
      for f in /Library/LaunchAgents/*.plist /Library/LaunchDaemons/*.plist "$HOME_DIR"/Library/LaunchAgents/*.plist; do
        [ -f "$f" ] || continue
        local p; p="$(plutil -extract Program raw -o - "$f" 2>/dev/null || plutil -extract ProgramArguments.0 raw -o - "$f" 2>/dev/null)"
        printf '%s\t%s\t%s\n' "$(basename "$f" .plist)" "$p" "$(dirname "$f")"
      done
    else
      for f in "$HOME_DIR"/.config/autostart/*.desktop /etc/xdg/autostart/*.desktop; do
        [ -f "$f" ] || continue
        case "$f" in /etc/xdg/*) continue ;; esac
        printf '%s\t%s\t%s\n' "$(basename "$f" .desktop)" "$(grep -m1 '^Exec=' "$f" | cut -d= -f2- | awk '{print $1}')" 'autostart'
      done
      for f in /etc/systemd/system/*.service; do
        [ -f "$f" ] || continue
        printf '%s\t%s\t%s\n' "$(basename "$f" .service)" "$(grep -m1 '^ExecStart=' "$f" | cut -d= -f2- | sed 's/^[-@+!]*//' | awk '{print $1}')" 'systemd'
      done
      { crontab -l 2>/dev/null; [ "$IS_ROOT" = 1 ] && cat /etc/crontab /etc/cron.d/* 2>/dev/null; } | grep -vE '^[[:space:]]*(#|$|[A-Z_]+=)' | while IFS= read -r line; do
        # The last program path on the line is the one that runs ("test -x /a && /a" or "[ -d x ] || /b").
        printf '%s\t%s\t%s\n' 'cron' "$(printf '%s' "$line" | awk '{p=""; for(i=6;i<=NF;i++) if($i ~ /^\/[^ ]*[a-z]/ && $(i-1) !~ /^-[a-z]$/) p=$i; print p}' | sed 's/;$//')" 'cron'
      done
    fi
  } | sort -u | head -n 200 | {
    local first=1 name path where
    while IFS="$(printf '\t')" read -r name path where; do
      [ "$first" = 1 ] || printf ','; first=0
      printf '{"name":%s,"path":%s,"where":%s}' "$(js "$name" 80)" "$(js "$path" 250)" "$(js "$where" 60)"
    done
  }
  printf ']}'
}

ext_name() { # a Chromium extension folder -> its readable name
  local dir="$1" m n key
  m="$(ls -d "$dir"/*/ 2>/dev/null | tail -n 1)"; [ -f "$m/manifest.json" ] || return
  n="$(tr -d '\n' <"$m/manifest.json" | sed -n 's/.*"name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n 1)"
  case "$n" in __MSG_*)
    key="$(printf '%s' "$n" | sed 's/^__MSG_//; s/__$//')"
    for loc in en en_US en_GB; do
      [ -f "$m/_locales/$loc/messages.json" ] || continue
      n="$(tr -d '\n' <"$m/_locales/$loc/messages.json" | grep -io "\"$key\"[[:space:]]*:[[:space:]]*{[^}]*" | sed -n 's/.*"message"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n 1)"
      [ -n "$n" ] && break
    done ;;
  esac
  printf '%s' "$n"
}

check_browser() {
  # Built-in parts of Chrome that live in the same folder.
  local builtin=' ghbmnnjooekpmoecnnnilnnbdlolhkhi nmmhkkegccagdldgiimedpiccmgmieda pkedcjkdefgpdelpbcmbmeomcjbeemfm aapocclcgogkmnckokdopfmhonfmgoek apdfllckaahabafndbhieahigkjlhalf blpcfgokakmgnkcojhhkbfbldkacnbeo felcaaldnbdncclmgdcncolpebgiejap pjkljhegncpnkpknbcohdijeoejaedia aohghmighlieiainnegkcijnfilokake mhjfbmdgcfjbbpaeojofohoefgiehjai '
  local base prof id name root
  if [ "$OS_KIND" = mac ]; then root="$HOME_DIR/Library/Application Support"; else root="$HOME_DIR/.config"; fi
  printf '{"extensions":['
  # Folder names may contain spaces (macOS "Microsoft Edge"), so walk them line by line.
  if [ "$OS_KIND" = mac ]; then printf 'Google/Chrome\tchrome\nMicrosoft Edge\tedge\nBraveSoftware/Brave-Browser\tbrave\nChromium\tchromium\n'
  else printf 'google-chrome\tchrome\nmicrosoft-edge\tedge\nBraveSoftware/Brave-Browser\tbrave\nchromium\tchromium\n'; fi | while IFS="$(printf '\t')" read -r base name; do
    for prof in "$root/$base"/*/Extensions; do
      [ -d "$prof" ] || continue
      for d in "$prof"/*; do
        [ -d "$d" ] || continue
        id="$(basename "$d")"
        case "$builtin" in *" $id "*) continue ;; esac
        printf '%s\t%s\t%s\n' "$name" "$id" "$(ext_name "$d")"
      done
    done
  done | sort -u | head -n 150 | {
    local first=1 b i n
    while IFS="$(printf '\t')" read -r b i n; do
      [ "$first" = 1 ] || printf ','; first=0
      printf '{"browser":%s,"id":%s,"name":%s}' "$(js "$b" 20)" "$(js "$i" 40)" "$(js "$n" 80)"
    done
  }
  printf ']}'
}

check_network() {
  local gw dns ssid='' auth='' proxy='' hosts
  if [ "$OS_KIND" = mac ]; then
    gw="$(route -n get default 2>/dev/null | awk '/gateway:/{print $2}')"
    dns="$(scutil --dns 2>/dev/null | awk '/nameserver\[[0-9]+\]/{print $3}' | sort -u | jlines 6)"
    local air; air="$(run_to 20 system_profiler SPAirPortDataType 2>/dev/null | awk '/Current Network Information:/{f=1; next} f && /:$/ && !n {n=$0; next} f && /Security:/{print n"\t"$0; exit}')"
    if [ -n "$air" ]; then ssid="$(printf '%s' "$air" | cut -f1 | sed 's/^ *//; s/:$//')"; auth="$(printf '%s' "$air" | cut -f2 | sed 's/.*Security: *//')"; fi
    proxy="$(scutil --proxy 2>/dev/null | awk '/HTTPEnable : 1/{e=1} /HTTPProxy :/{h=$3} /HTTPPort :/{p=$3} END{if(e&&h)print h":"p}')"
  else
    gw="$(ip route show default 2>/dev/null | awk '/default/{print $3; exit}')"
    if have resolvectl; then dns="$(resolvectl dns 2>/dev/null | cut -d: -f2- | tr ' ' '\n' | grep -E '^[0-9a-f.:]+$' | sort -u | jlines 6)"; else dns="$(awk '/^nameserver/{print $2}' /etc/resolv.conf 2>/dev/null | jlines 6)"; fi
    if have nmcli; then
      local w; w="$(nmcli -t -f ACTIVE,SSID,SECURITY dev wifi 2>/dev/null | grep '^yes:' | head -n 1)"
      if [ -n "$w" ]; then ssid="$(printf '%s' "$w" | cut -d: -f2)"; auth="$(printf '%s' "$w" | cut -d: -f3-)"; [ -z "$auth" ] && auth='Open'; fi
    fi
    proxy="${https_proxy:-${HTTPS_PROXY:-${http_proxy:-${HTTP_PROXY:-}}}}"
  fi
  hosts="$(grep -vE '^[[:space:]]*(#|$)' /etc/hosts 2>/dev/null | awk '{for(i=2;i<=NF;i++){ if($i ~ /^#/) break; print $1"\t"$i }}' | grep -vE '	(localhost|localhost\.localdomain|ip6-[a-z]+|broadcasthost)$' | head -n 100 | {
    local first=1 h_ip h_name
    printf '['
    while IFS="$(printf '\t')" read -r h_ip h_name; do
      [ "$first" = 1 ] || printf ','; first=0
      printf '{"host":%s,"ip":%s}' "$(js "$h_name" 120)" "$(js "$h_ip" 45)"
    done
    printf ']'
  })"
  # Not the proxy itself: only where it points, and only when it is set.
  printf '{"gateway":%s,"dns":%s,"ssid":%s,"wifi_auth":%s,"hosts":%s,"proxy":%s}' "$(js "$gw" 45)" "${dns:-[]}" "$(js "$ssid" 64)" "$(js "$auth" 40)" "$hosts" "$(js "$(printf '%s' "$proxy" | sed 's#://[^@/]*@#://#')" 200)"
}

probe() { # IP PORT -> prints PORT when it answers within a second
  if [ "$OS_KIND" = mac ]; then nc -z -G 1 -w 1 "$1" "$2" >/dev/null 2>&1 && echo "$2"
  else run_to 1 bash -c "exec 3<>/dev/tcp/$1/$2" >/dev/null 2>&1 && echo "$2"; fi
}

check_lan() {
  local me gw tool='native' subnet hosts
  gw="$(if [ "$OS_KIND" = mac ]; then route -n get default 2>/dev/null | awk '/gateway:/{print $2}'; else ip route show default 2>/dev/null | awk '/default/{print $3; exit}'; fi)"
  if [ "$OS_KIND" = mac ]; then
    local ifc; ifc="$(route -n get default 2>/dev/null | awk '/interface:/{print $2}')"
    me="$(ipconfig getifaddr "${ifc:-en0}" 2>/dev/null)"
  else
    me="$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p')"
  fi
  # For tests only: pretend to be at this address (still only private or loopback ranges).
  if [ -n "${ARMOR_LAN_SELF:-}" ]; then me="$ARMOR_LAN_SELF"; gw="${ARMOR_LAN_GATEWAY:-}"; fi
  case "$me" in 10.*|192.168.*|172.1[6-9].*|172.2[0-9].*|172.3[01].*) ;; 127.*) [ -n "${ARMOR_LAN_SELF:-}" ] || me='' ;; *) me='' ;; esac
  if [ -z "$me" ]; then printf '{"tool":"none","subnet":"","devices":[],"skipped":"not_private"}'; return; fi
  subnet="${me%.*}.0/24"
  : >"$TMP/lan_hosts"
  if have nmap; then
    tool="nmap $(nmap --version 2>/dev/null | awk 'NR==1{print $3}')"
    run_to 120 nmap -sn -n -T4 "$subnet" -oG - 2>/dev/null | awk '/Status: Up/{print $2}' >>"$TMP/lan_hosts"
  else
    local i=1
    while [ $i -le 254 ]; do
      if [ "$OS_KIND" = mac ]; then { ping -c 1 -t 1 "${me%.*}.$i" >/dev/null 2>&1 && echo "${me%.*}.$i" >>"$TMP/lan_hosts"; } &
      else { ping -c 1 -W 1 "${me%.*}.$i" >/dev/null 2>&1 && echo "${me%.*}.$i" >>"$TMP/lan_hosts"; } & fi
      i=$((i + 1))
    done
    wait
  fi
  # The neighbour table gives the network card addresses.
  if [ "$OS_KIND" = mac ]; then arp -an 2>/dev/null | sed -n 's/.*(\([0-9.]*\)) at \([0-9a-f:]*\) .*/\1 \2/p'
  else ip -4 neigh show 2>/dev/null | awk '$0 ~ /lladdr/ && $NF != "FAILED" {for(i=1;i<=NF;i++) if($i=="lladdr") print $1, $(i+1)}'; fi | grep "^${me%.*}\." >"$TMP/lan_arp"
  { awk '{print $1}' "$TMP/lan_arp"; cat "$TMP/lan_hosts"; [ -n "$gw" ] && echo "$gw"; } | grep "^${me%.*}\." | sort -u -t. -k4,4n | head -n 254 >"$TMP/lan_all"
  hosts="$(grep -vx "$me" "$TMP/lan_all")"
  if have nmap && [ -n "$hosts" ]; then
    run_to 300 nmap -n -Pn -sT -T4 --max-retries 1 --host-timeout 30s -p "$(echo $LAN_PORTS | tr ' ' ',')" --open -oG - $hosts 2>/dev/null \
      | awk '/Ports:/{ip=$2; s=""; n=split($0,a,"Ports: "); split(a[2],p,", "); for(i in p){split(p[i],q,"/"); if(q[2]=="open") s=s" "q[1]} print ip s}' >"$TMP/lan_ports"
  else
    : >"$TMP/lan_ports"
    for h in $hosts; do
      ( ports=''; for p in $LAN_PORTS; do o="$(probe "$h" "$p")"; [ -n "$o" ] && ports="$ports $o"; done; echo "$h$ports" >>"$TMP/lan_ports" ) &
    done
    wait
  fi
  printf '{"tool":%s,"subnet":%s,"devices":[' "$(js "$tool" 30)" "$(js "$subnet" 45)"
  local first=1 ipaddr mac ports
  for ipaddr in $(cat "$TMP/lan_all"); do
    mac="$(awk -v i="$ipaddr" '$1==i{print $2; exit}' "$TMP/lan_arp")"
    [ "$ipaddr" = "$me" ] && mac="$(if [ "$OS_KIND" = mac ]; then ifconfig 2>/dev/null | awk -v i="$me" '/ether/{m=$2} $0 ~ "inet "i" "{print m; exit}'; else cat "/sys/class/net/$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p')/address" 2>/dev/null; fi)"
    ports="$(awk -v i="$ipaddr" '$1==i{$1=""; print; exit}' "$TMP/lan_ports" | tr -s ' ' ',' | sed 's/^,//; s/,$//')"
    [ "$first" = 1 ] || printf ','; first=0
    printf '{"ip":%s,"mac":%s,"ports":[%s],"gateway":%s,"self":%s}' "$(js "$ipaddr" 45)" "$(js "$mac" 20)" "$ports" "$( [ "$ipaddr" = "$gw" ] && echo true || echo false)" "$( [ "$ipaddr" = "$me" ] && echo true || echo false)"
  done
  printf ']}'
}

check_malware() {
  local tool='' scanned=0 note=''
  : >"$TMP/threats"
  if have clamscan; then
    tool="ClamAV $(clamscan --version 2>/dev/null | cut -d/ -f1 | awk '{print $2}')"
    if [ "$SCAN" = 1 ]; then
      local dirs=''
      for d in "$HOME_DIR/Downloads" "$HOME_DIR/Desktop" /tmp /var/tmp; do [ -d "$d" ] && dirs="$dirs $d"; done
      run_to 1800 clamscan -ri --no-summary --max-filesize=50M --max-scansize=200M $dirs 2>/dev/null | sed -n 's/^\(.*\): \(.*\) FOUND$/\2\t\1/p' | head -n 50 >"$TMP/threats"
      scanned=1
    else note='scan_not_asked'; fi
  else
    note='not_installed'
  fi
  printf '{"tool":%s,"scanned":%s,"note":%s,"threats":[' "$(js "$tool" 40)" "$(jb "$scanned")" "$(js "$note" 40)"
  local first=1 name path
  while IFS="$(printf '\t')" read -r name path; do
    [ -n "$name" ] || continue
    [ "$first" = 1 ] || printf ','; first=0
    printf '{"name":%s,"path":%s}' "$(js "$name" 80)" "$(js "$path" 200)"
  done <"$TMP/threats"
  printf ']}'
}

# Back doors in web folders. The same patterns as Armor's YARA rules; YARA is used when installed.
YARA_RULES='rule armor_php_eval_decode { strings: $a = /eval\s*\(\s*(base64_decode|gzinflate|gzuncompress|str_rot13)\s*\(/ condition: $a }
rule armor_php_exec_request { strings: $a = /(assert|eval|system|passthru|shell_exec|exec|popen|proc_open)\s*\(\s*\$_(GET|POST|REQUEST|COOKIE)/ condition: $a }
rule armor_php_preg_e { strings: $a = /preg_replace\s*\(\s*["\x27].{1,80}\/e["\x27]/ condition: $a }
rule armor_shell_names { strings: $a = /(c99shell|r57shell|FilesMan|b374k|IndoXploit|wso_version|Alfa-?Shell)/ nocase condition: $a }'
check_web() {
  local roots='' r
  for r in /var/www /usr/share/nginx/html /srv/www /srv/http "$HOME_DIR/public_html"; do [ -d "$r" ] && roots="$roots $r"; done
  if [ "$IS_ROOT" = 1 ]; then for r in /home/*/public_html /home/*/www; do [ -d "$r" ] && roots="$roots $r"; done; fi
  : >"$TMP/web_hits"
  local files=0 tool='grep'
  if [ -n "$roots" ]; then
    find $roots -xdev -type f \( -name '*.php' -o -name '*.phtml' -o -name '*.php5' -o -name '*.php7' -o -name '*.inc' -o -name '*.jsp' -o -name '*.aspx' \) -size -2M 2>/dev/null | head -n 20000 >"$TMP/web_files"
    files="$(wc -l <"$TMP/web_files" | tr -d ' ')"
    if have yara; then
      tool="yara $(yara --version 2>/dev/null)"
      printf '%s\n' "$YARA_RULES" >"$TMP/rules.yar"
      while IFS= read -r f; do run_to 10 yara -w "$TMP/rules.yar" "$f" 2>/dev/null; done <"$TMP/web_files" | awk '{print $2"\t"$1}' | head -n 50 >"$TMP/web_hits"
    else
      tr '\n' '\0' <"$TMP/web_files" | xargs -0 grep -lEI 'eval[[:space:]]*\([[:space:]]*(base64_decode|gzinflate|gzuncompress|str_rot13)[[:space:]]*\(' 2>/dev/null | sed 's/$/\tarmor_php_eval_decode/' >>"$TMP/web_hits"
      tr '\n' '\0' <"$TMP/web_files" | xargs -0 grep -lEI '(assert|eval|system|passthru|shell_exec|exec|popen|proc_open)[[:space:]]*\([[:space:]]*\$_(GET|POST|REQUEST|COOKIE)' 2>/dev/null | sed 's/$/\tarmor_php_exec_request/' >>"$TMP/web_hits"
      tr '\n' '\0' <"$TMP/web_files" | xargs -0 grep -liEI '(c99shell|r57shell|FilesMan|b374k|IndoXploit|wso_version|Alfa-?Shell)' 2>/dev/null | sed 's/$/\tarmor_shell_names/' >>"$TMP/web_hits"
    fi
  fi
  printf '{"tool":%s,"roots":%s,"files_checked":%s,"suspicious":[' "$(js "$tool" 40)" "$(printf '%s\n' $roots | jlines 20)" "$(jn "$files")"
  local first=1 path rule
  sort -u "$TMP/web_hits" | head -n 50 | while IFS="$(printf '\t')" read -r path rule; do
    [ -n "$path" ] || continue
    [ "$first" = 1 ] || printf ','; first=0
    printf '{"path":%s,"rule":%s}' "$(js "$path" 200)" "$(js "$rule" 40)"
  done
  printf ']}'
}

check_osquery() {
  if ! have osqueryi; then printf '{"installed":false}'; return; fi
  local v rows
  v="$(osqueryi --version 2>/dev/null | awk '{print $NF}')"
  rows="$(run_to 60 osqueryi --json "SELECT name, pid FROM processes WHERE on_disk = 0 AND path != '' LIMIT 30" 2>/dev/null | tr -d '\n' | sed 's/\[//; s/\]//; s/},{/}\n{/g' | while IFS= read -r o; do
    n="$(printf '%s' "$o" | jget name)"; p="$(printf '%s' "$o" | jget pid)"
    [ -n "$n" ] && printf '{"name":%s,"pid":%s},' "$(js "$n" 60)" "$(js "$p" 10)"
  done)"
  printf '{"installed":true,"version":%s,"no_disk":[%s]}' "$(js "$v" 20)" "${rows%,}"
}

check_containers() {
  if ! have docker || ! docker info >/dev/null 2>&1; then printf '{"docker":false}'; return; fi
  local images; images="$(docker image ls --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | grep -v '<none>' | head -n 50)"
  printf '{"docker":true,"images":%s,"trivy":[' "$(jn "$(printf '%s\n' "$images" | grep -c . || true)")"
  if have trivy; then
    local first=1 img out
    for img in $(printf '%s\n' "$images" | head -n 3); do
      out="$(run_to 600 trivy image --quiet --scanners vuln --severity HIGH,CRITICAL --format json "$img" 2>/dev/null)"
      [ -n "$out" ] || continue
      [ "$first" = 1 ] || printf ','; first=0
      printf '{"image":%s,"critical":%s,"high":%s}' "$(js "$img" 100)" "$(printf '%s' "$out" | grep -o '"Severity": *"CRITICAL"' | wc -l | tr -d ' ')" "$(printf '%s' "$out" | grep -o '"Severity": *"HIGH"' | wc -l | tr -d ' ')"
    done
  fi
  printf ']}'
}

svc_active() { systemctl is-active "$1" >/dev/null 2>&1 && echo 1 || { pgrep -x "$2" >/dev/null 2>&1 && echo 1 || echo 0; }; }
check_server() {
  if [ "$OS_KIND" != linux ]; then printf '{}'; return; fi
  local cs_inst=0 cs_run decisions='' wz_inst=0 wz_run su_run alerts='' top='[]' zk_run notices='' fb_run banned=''
  have cscli && cs_inst=1; cs_run="$(svc_active crowdsec crowdsec)"
  [ "$IS_ROOT" = 1 ] && have cscli && decisions="$(run_to 20 cscli decisions list -o raw 2>/dev/null | tail -n +2 | grep -c . || true)"
  [ -d /var/ossec ] && wz_inst=1; wz_run="$(svc_active wazuh-agent wazuh-agentd)"
  su_run="$(svc_active suricata Suricata-Main)"
  if [ -r /var/log/suricata/eve.json ]; then
    local since; since="$(date -d '-24 hours' +%Y-%m-%dT%H:%M 2>/dev/null)"
    tail -c 50000000 /var/log/suricata/eve.json | grep '"event_type":"alert"' | awk -v s="$since" -F'"timestamp":"' '{ if (substr($2,1,16) >= s) print }' >"$TMP/eve"
    alerts="$(grep -c . "$TMP/eve" || true)"
    top="$(grep -o '"signature":"[^"]*"' "$TMP/eve" | cut -d'"' -f4 | sort | uniq -c | sort -rn | head -n 10 | {
      local first=1 c sig; printf '['
      while read -r c sig; do [ "$first" = 1 ] || printf ','; first=0; printf '{"sig":%s,"count":%s}' "$(js "$sig" 120)" "$(jn "$c")"; done
      printf ']'; })"
  fi
  zk_run="$( pgrep -x zeek >/dev/null 2>&1 && echo 1 || echo 0)"
  for f in /opt/zeek/logs/current/notice.log /usr/local/zeek/logs/current/notice.log /var/log/zeek/current/notice.log; do [ -r "$f" ] && notices="$(grep -vc '^#' "$f" || true)" && break; done
  fb_run="$(svc_active fail2ban fail2ban-server)"
  if [ "$IS_ROOT" = 1 ] && have fail2ban-client && [ "$fb_run" = 1 ]; then
    banned=0
    for j in $(fail2ban-client status 2>/dev/null | sed -n 's/.*Jail list:[[:space:]]*//p' | tr ',' ' '); do
      banned=$((banned + $(fail2ban-client status "$j" 2>/dev/null | awk -F: '/Currently banned/{gsub(/ /,"",$2); print $2+0}')))
    done
  fi
  printf '{"crowdsec":{"installed":%s,"running":%s,"decisions":%s},"wazuh":{"installed":%s,"running":%s},"suricata":{"running":%s,"alerts_24h":%s,"top":%s},"zeek":{"running":%s,"notices":%s},"fail2ban":{"running":%s,"banned":%s}}' \
    "$(jb $cs_inst)" "$(jb "$cs_run")" "$(jn "$decisions")" "$(jb $wz_inst)" "$(jb "$wz_run")" "$(jb "$su_run")" "$(jn "$alerts")" "$top" "$(jb "$zk_run")" "$(jn "$notices")" "$(jb "$fb_run")" "$(jn "$banned")"
}

# Checks that need the administrator to see everything.
needs_root() {
  case "$1:$OS_KIND" in
    firewall:linux|accounts:linux|ports:mac|server:linux) [ "$IS_ROOT" = 1 ] || echo needs_admin ;;
  esac
}

tool_versions() {
  local first=1 t v
  printf '{'
  for t in nmap osqueryi clamscan yara trivy cscli suricata zeek docker; do
    have "$t" || continue
    case "$t" in
      nmap) v="$(nmap --version 2>/dev/null | awk 'NR==1{print $3}')" ;;
      osqueryi) v="$(osqueryi --version 2>/dev/null | awk '{print $NF}')" ;;
      clamscan) v="$(clamscan --version 2>/dev/null | awk '{print $2}' | cut -d/ -f1)" ;;
      yara) v="$(yara --version 2>/dev/null)" ;;
      trivy) v="$(trivy --version 2>/dev/null | awk 'NR==1{print $2}')" ;;
      cscli) v="$(cscli version 2>&1 | awk '/version:/{print $2; exit}')" ;;
      suricata) v="$(suricata -V 2>/dev/null | awk '{print $NF}')" ;;
      *) v='yes' ;;
    esac
    [ "$first" = 1 ] || printf ','; first=0
    printf '%s:%s' "$(js "${t%i}" 30)" "$(js "${v:-yes}" 60)"
  done
  printf '}'
}

# ---------- run one job ----------

run_job() { # JOB_ID "check check ..." SCAN
  local job="$1" checks="$2" started; SCAN="$3"; started="$(date +%s)"
  local out="$TMP/report.json" first=1 skipped='' c reason
  printf '{"job":%s,"report":{"v":1,"helper":"%s","os":"%s","admin":%s,"checks":{' "$(js "$job" 60)" "$VERSION" "$OS_KIND" "$(jb "$IS_ROOT")" >"$out"
  for c in $checks; do
    case "$CHECKS_KNOWN" in *" $c "*) ;; *) continue ;; esac
    say "  checking: $c"
    reason="$(needs_root "$c")"
    [ -n "$reason" ] && skipped="$skipped,$(js "$c" 20):$(js "$reason" 40)"
    local part; part="$("check_$c" 2>/dev/null)"
    [ -n "$part" ] || continue
    [ "$first" = 1 ] || printf ',' >>"$out"; first=0
    printf '%s:%s' "$(js "$c" 20)" "$part" >>"$out"
  done
  printf '},"skipped":{%s},"tools":%s,"took_ms":%s}}' "${skipped#,}" "$(tool_versions)" "$(( ($(date +%s) - started) * 1000 ))" >>"$out"
  # For testing: ARMOR_SAVE=file keeps a copy of exactly what is sent.
  [ -n "${ARMOR_SAVE:-}" ] && cp "$out" "$ARMOR_SAVE"
  local body status
  body="$(http POST /helper/report "$out")"; status="$(cat "$TMP/status")"
  if [ "$status" != 200 ]; then
    say "Armor: the result could not be sent (HTTP $status). $(printf '%s' "$body" | jget error)"
    return 3
  fi
  if [ "$QUIET" = 0 ]; then
    local d w i
    d="$(printf '%s' "$body" | jgetraw danger)"; w="$(printf '%s' "$body" | jgetraw warn)"; i="$(printf '%s' "$body" | jgetraw info)"
    say ''
    say "Done. Serious: ${d:-0}   To fix: ${w:-0}   Good to know: ${i:-0}"
    printf '%s' "$body" | grep -oE '"level":"[a-z]+","title":\{"ar":"([^"\\]|\\.)*","en":"([^"\\]|\\.)*"' | sed -E 's/^"level":"([a-z]+)".*,"en":"(([^"\\]|\\.)*)"$/\1|\2/; s/\\"/"/g' | head -n 8 | while IFS='|' read -r lv t; do
      case "$lv" in danger) say "  [!!] $t" ;; warn) say "  [! ] $t" ;; *) say "  [i ] $t" ;; esac
    done
    say ''
    say "See every result and how to fix it in your Armor console: $CONSOLE"
  fi
}

# ---------- watching: a schedule that asks Armor for work ----------

install_watch() {
  mkdir -p "$STATE_DIR" && chmod 700 "$STATE_DIR"
  printf '%s\n' "$TOKEN" >"$STATE_DIR/key" && chmod 600 "$STATE_DIR/key"
  printf '%s\n' "$API" >"$STATE_DIR/api"
  cp "$0" "$STATE_DIR/armor.sh" && chmod 700 "$STATE_DIR/armor.sh"
  local run="/bin/bash $STATE_DIR/armor.sh --poll"
  if [ "$OS_KIND" = mac ]; then
    local dir plist
    if [ "$IS_ROOT" = 1 ]; then dir=/Library/LaunchDaemons; else dir="$HOME/Library/LaunchAgents"; fi
    mkdir -p "$dir"; plist="$dir/com.radiant-iraq.armor-helper.plist"
    cat >"$plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.radiant-iraq.armor-helper</string>
<key>ProgramArguments</key><array><string>/bin/bash</string><string>$STATE_DIR/armor.sh</string><string>--poll</string></array>
<key>StartInterval</key><integer>1800</integer>
<key>RunAtLoad</key><true/>
<key>StandardOutPath</key><string>$STATE_DIR/log.txt</string>
<key>StandardErrorPath</key><string>$STATE_DIR/log.txt</string>
</dict></plist>
EOF
    launchctl unload "$plist" >/dev/null 2>&1; launchctl load "$plist" >/dev/null 2>&1
  elif [ "$IS_ROOT" = 1 ] && have systemctl && [ -d /run/systemd/system ]; then
    cat >/etc/systemd/system/armor-helper.service <<EOF
[Unit]
Description=Armor device check (asks Armor for work)
After=network-online.target
[Service]
Type=oneshot
ExecStart=$run
Nice=10
EOF
    cat >/etc/systemd/system/armor-helper.timer <<EOF
[Unit]
Description=Armor device check every 30 minutes
[Timer]
OnBootSec=5min
OnUnitActiveSec=30min
RandomizedDelaySec=120
[Install]
WantedBy=timers.target
EOF
    systemctl daemon-reload && systemctl enable --now armor-helper.timer >/dev/null 2>&1
  else
    ( crontab -l 2>/dev/null | grep -v 'armor-helper/armor.sh'; echo "*/30 * * * * $run >>$STATE_DIR/log.txt 2>&1" ) | crontab -
  fi
  say "Armor will check this device once a day and whenever you ask from the console."
  say "To stop: bash $STATE_DIR/armor.sh --uninstall"
}

uninstall() {
  [ -f "$STATE_DIR/key" ] && TOKEN="$(cat "$STATE_DIR/key")" && API="$(cat "$STATE_DIR/api" 2>/dev/null || echo "$API")" && http POST /helper/bye >/dev/null
  if [ "$OS_KIND" = mac ]; then
    for p in /Library/LaunchDaemons/com.radiant-iraq.armor-helper.plist "$HOME/Library/LaunchAgents/com.radiant-iraq.armor-helper.plist"; do
      [ -f "$p" ] && launchctl unload "$p" >/dev/null 2>&1 && rm -f "$p"
    done
  else
    if [ -f /etc/systemd/system/armor-helper.timer ] && [ "$IS_ROOT" = 1 ]; then
      systemctl disable --now armor-helper.timer >/dev/null 2>&1; rm -f /etc/systemd/system/armor-helper.timer /etc/systemd/system/armor-helper.service; systemctl daemon-reload
    fi
    crontab -l 2>/dev/null | grep -q 'armor-helper/armor.sh' && crontab -l 2>/dev/null | grep -v 'armor-helper/armor.sh' | crontab -
  fi
  rm -rf "$STATE_DIR"
  say 'Armor: removed. Nothing of Armor is left on this device.'
}

# ---------- main ----------

have curl || { echo 'Armor needs curl. Install it and run the command again.' >&2; exit 69; }

if [ "$MODE" = uninstall ]; then uninstall; exit 0; fi

if [ "$MODE" = poll ]; then
  [ -f "$STATE_DIR/key" ] || exit 0
  mkdir "$STATE_DIR/lock" 2>/dev/null || { [ -n "$(find "$STATE_DIR/lock" -mmin +120 2>/dev/null)" ] && rmdir "$STATE_DIR/lock" && mkdir "$STATE_DIR/lock"; } || exit 0
  trap 'rmdir "$STATE_DIR/lock" 2>/dev/null; rm -rf "$TMP"' EXIT
  TOKEN="$(cat "$STATE_DIR/key")"; API="$(cat "$STATE_DIR/api" 2>/dev/null || echo "$API")"
  body="$(http GET /helper/job)"; status="$(cat "$TMP/status")"
  if [ "$status" = 401 ]; then uninstall; exit 0; fi
  [ "$status" = 200 ] || exit 0
  job="$(printf '%s' "$body" | sed -n 's/.*"job":{"id":"\([^"]*\)".*/\1/p')"
  [ -n "$job" ] || exit 0
  checks="$(printf '%s' "$body" | sed -n 's/.*"checks":\[\([^]]*\)\].*/\1/p' | tr -d '"' | tr ',' ' ')"
  scan="$(printf '%s' "$body" | jgetraw scan)"
  echo "$(date '+%Y-%m-%d %H:%M') job $job"
  run_job "$job" "$checks" "$([ "$scan" = true ] && echo 1 || echo 0)"
  exit $?
fi

CODE="$(printf '%s' "$CODE" | tr 'a-z' 'A-Z' | tr -cd 'A-Z0-9')"
if [ ${#CODE} -ne 8 ]; then echo 'Armor: run the command exactly as the console shows it (it carries your code).' >&2; exit 64; fi

say ''
say "Armor device check $VERSION for $( [ "$OS_KIND" = mac ] && echo macOS || echo Linux ) on $(hostname 2>/dev/null)"
say 'It reads settings and lists on this device and your network, and sends the facts to your Armor account.'
say 'It does not change anything, read your files or passwords, or run commands sent from outside.'
[ "$IS_ROOT" = 1 ] || say 'Tip: run it with sudo for the full check (some settings need the administrator).'
[ "$WATCH" = 1 ] && say 'It will also stay and check this device once a day (you can stop it any time).'
if [ "$YES" = 0 ] && [ -t 0 ]; then
  printf 'Start? [Y/n] '; read -r ans
  case "$ans" in n*|N*) say 'Stopped. Nothing was sent.'; exit 0 ;; esac
fi

name="$(hostname 2>/dev/null | cut -c1-60)"
osv="$(if [ "$OS_KIND" = mac ]; then echo "macOS $(sw_vers -productVersion 2>/dev/null)"; else (. /etc/os-release 2>/dev/null && echo "${PRETTY_NAME:-Linux}"); fi)"
printf '{"code":%s,"os":"%s","name":%s,"os_version":%s,"helper":"%s","admin":%s}' "$(js "$CODE" 20)" "$OS_KIND" "$(js "$name" 60)" "$(js "$osv" 80)" "$VERSION" "$(jb "$IS_ROOT")" >"$TMP/pair.json"
body="$(http POST /helper/pair "$TMP/pair.json")"; status="$(cat "$TMP/status")"
if [ "$status" != 201 ]; then
  err="$(printf '%s' "$body" | jget error)"
  case "$err" in
    bad_code) echo 'Armor: this code is used or expired. Make a new one in the console.' >&2 ;;
    wrong_os) echo 'Armor: this code was made for another system. Pick the right one in the console.' >&2 ;;
    '') echo "Armor: could not reach Armor ($(cat "$TMP/curlerr" 2>/dev/null | head -n 1)). Check the internet and try again." >&2 ;;
    *) echo "Armor: pairing failed ($err)." >&2 ;;
  esac
  exit 2
fi
TOKEN="$(printf '%s' "$body" | jget token)"
job="$(printf '%s' "$body" | sed -n 's/.*"job":{"id":"\([^"]*\)".*/\1/p')"
checks="$(printf '%s' "$body" | sed -n 's/.*"checks":\[\([^]]*\)\].*/\1/p' | tr -d '"' | tr ',' ' ')"
say 'Paired with your Armor account. Checking...'
run_job "$job" "$checks" 0 || exit 3
[ "$WATCH" = 1 ] && install_watch
exit 0
