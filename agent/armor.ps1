<#
  Armor device check for Windows (Windows PowerShell 5.1 and PowerShell 7).

  The Armor console gives you the command that downloads this file, checks that it is the file
  Armor published, and runs it with your pairing code:

    armor.ps1 -Code ABCD-2345            check this PC once, send the result to your Armor account
    armor.ps1 -Code ABCD-2345 -Watch     and keep checking it once a day, and when you ask from the console
    armor.ps1 -Uninstall                 stop watching and remove everything this script added

  What it does: reads settings and lists (updates, antivirus, firewall, open ports, startup items,
  browser extensions, devices on your network...) and sends those facts to Armor, which explains them.
  What it never does: change a setting, read your files or passwords, or run anything the server
  sends. The server can only name checks from the list below.

  This file is plain ASCII on purpose: Windows PowerShell 5.1 reads scripts without a BOM as ANSI.
#>
[CmdletBinding()]
param(
  [string]$Code = '',
  [switch]$Watch,
  [switch]$Yes,
  [string]$Api = '',
  [switch]$Poll,
  [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-StrictMode -Off

$Version = '1.0.0'
if (-not $Api) { $Api = if ($env:ARMOR_API) { $env:ARMOR_API } else { 'https://armor-api.radiant-iraq.com' } }
$Api = $Api.TrimEnd('/')
$Console = 'https://armor.radiant-iraq.com/#devices'
$Known = @('system','updates','protection','firewall','disk','accounts','remote','ports','startup','browser','network','lan','malware','osquery','containers','server','web')
$LanPorts = @(21,22,23,80,443,445,554,3389,5555,5900,7547,8000,8080,8291,8443,9100,34567,37777)
$IsAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$StateDir = if ($IsAdmin) { Join-Path $env:ProgramData 'ArmorHelper' } else { Join-Path $env:LOCALAPPDATA 'ArmorHelper' }
$TaskName = 'Armor device check'
$Quiet = [bool]$Poll
$Script:Skipped = [ordered]@{}
$Script:Scan = $false
try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch {}

function Say([string]$t, [string]$color = '') {
  if ($Quiet) { return }
  if ($color) { Write-Host $t -ForegroundColor $color } else { Write-Host $t }
}
function Clip($v, [int]$max = 200) {
  if ($null -eq $v) { return '' }
  $s = ([string]$v) -replace '[\x00-\x1f\x7f]', ' '
  $s = $s.Trim()
  if ($s.Length -gt $max) { $s = $s.Substring(0, $max) }
  return $s
}
function Try-Get([scriptblock]$b) { try { & $b } catch { $null } }
function Reg($path, $name) { try { (Get-ItemProperty -Path $path -Name $name -ErrorAction Stop).$name } catch { $null } }
function DaysAgo($date) { if ($date) { [int][math]::Floor(((Get-Date) - [datetime]$date).TotalDays) } else { $null } }

# ---------- talking to Armor ----------

function Invoke-Armor([string]$Method, [string]$Path, $Body = $null, [string]$Token = '') {
  $headers = @{}
  if ($Token) { $headers['Authorization'] = "Bearer $Token" }
  $req = @{ Uri = "$Api$Path"; Method = $Method; Headers = $headers; UseBasicParsing = $true; TimeoutSec = 120 }
  if ($null -ne $Body) {
    $json = ConvertTo-Json -InputObject $Body -Depth 10 -Compress
    $req['Body'] = [Text.Encoding]::UTF8.GetBytes($json)
    $req['ContentType'] = 'application/json; charset=utf-8'
  }
  try {
    $r = Invoke-WebRequest @req
    $text = if ($r.Content -is [byte[]]) { [Text.Encoding]::UTF8.GetString($r.Content) } else { [string]$r.Content }
    return @{ Status = [int]$r.StatusCode; Json = (Try-Get { $text | ConvertFrom-Json }) }
  } catch {
    $status = 0; $text = ''
    $resp = $_.Exception.Response
    if ($resp) {
      $status = [int]$resp.StatusCode
      if ($_.ErrorDetails -and $_.ErrorDetails.Message) { $text = $_.ErrorDetails.Message }
      elseif ($resp -is [System.Net.HttpWebResponse]) { try { $text = (New-Object IO.StreamReader($resp.GetResponseStream())).ReadToEnd() } catch {} }
    }
    return @{ Status = $status; Json = (Try-Get { $text | ConvertFrom-Json }); Error = $_.Exception.Message }
  }
}

# ---------- the checks: each returns an object ----------

function Check-System {
  $os = Get-CimInstance Win32_OperatingSystem
  [ordered]@{ name = Clip $os.Caption 80; version = Clip $os.Version 40; build = Clip $os.BuildNumber 20; arch = Clip $env:PROCESSOR_ARCHITECTURE 20
    host = Clip $env:COMPUTERNAME 60; uptime_days = (DaysAgo $os.LastBootUpTime) }
}

function Check-Updates {
  $last = Try-Get { Get-HotFix | Where-Object { $_.InstalledOn } | Sort-Object InstalledOn -Descending | Select-Object -First 1 }
  $days = if ($last) { DaysAgo $last.InstalledOn } else { $null }
  $pending = $null; $security = $null
  # Asking Windows Update can take a while; give it 90 seconds.
  $job = Start-Job -ScriptBlock {
    $s = New-Object -ComObject Microsoft.Update.Session
    $r = $s.CreateUpdateSearcher().Search("IsInstalled=0 and Type='Software' and IsHidden=0")
    $all = @($r.Updates); $sec = @($all | Where-Object { $_.MsrcSeverity -or (@($_.Categories) | Where-Object { $_.Name -eq 'Security Updates' }) })
    "$($all.Count) $($sec.Count)"
  }
  if (Wait-Job $job -Timeout 90) { $out = Try-Get { Receive-Job $job }; if ($out -match '^(\d+) (\d+)$') { $pending = [int]$Matches[1]; $security = [int]$Matches[2] } }
  Remove-Job $job -Force -ErrorAction SilentlyContinue
  $noAuto = Reg 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU' 'NoAutoUpdate'
  $reboot = Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired'
  [ordered]@{ days_since_update = $days; pending = $pending; pending_security = $security; auto = ($noAuto -ne 1); reboot_needed = $reboot }
}

function Check-Protection {
  $av = @()
  $products = Try-Get { Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct }
  foreach ($p in @($products)) {
    if (-not $p) { continue }
    $state = [int]$p.productState
    $av += [ordered]@{ name = Clip $p.displayName 60; on = ((($state -shr 12) -band 0xF) -eq 1); up_to_date = ((($state -shr 4) -band 0xF) -eq 0) }
  }
  $mp = Try-Get { Get-MpComputerStatus }
  $o = [ordered]@{ av = $av; realtime = $null; signature_age_days = $null; tamper = $null }
  if ($mp -and $mp.AMServiceEnabled) {
    $o.realtime = [bool]$mp.RealTimeProtectionEnabled
    $o.signature_age_days = [int]$mp.AntivirusSignatureAge
    if ($null -ne $mp.IsTamperProtected) { $o.tamper = [bool]$mp.IsTamperProtected }
  }
  $o
}

function Check-Firewall {
  $p = @(Try-Get { Get-NetFirewallProfile })
  if (-not $p -or -not $p[0]) { return [ordered]@{ on = $null; profiles = @() } }
  [ordered]@{ on = -not ($p | Where-Object { -not $_.Enabled }); profiles = @($p | ForEach-Object { [ordered]@{ name = [string]$_.Name; on = [bool]$_.Enabled } }) }
}

function Check-Disk {
  $enc = $null
  if ($IsAdmin) {
    $v = Try-Get { Get-BitLockerVolume -MountPoint $env:SystemDrive }
    if ($v) { $enc = ([string]$v.ProtectionStatus -eq 'On') }
  }
  if ($null -eq $enc) {
    # Works without the administrator: 1 on, 2 off, 3 encrypting, 5 on but paused.
    $p = Try-Get { (New-Object -ComObject Shell.Application).NameSpace($env:SystemDrive + '\').Self.ExtendedProperty('System.Volume.BitLockerProtection') }
    if ($p -eq 1 -or $p -eq 3) { $enc = $true } elseif ($p -eq 2) { $enc = $false }
  }
  [ordered]@{ encrypted = $enc }
}

function Check-Accounts {
  $users = @(Try-Get { Get-CimInstance Win32_UserAccount -Filter 'LocalAccount=True' })
  $guest = $null; $nopw = @()
  foreach ($u in $users) {
    if (-not $u) { continue }
    if ($u.SID -match '-501$') { $guest = -not $u.Disabled }
    elseif (-not $u.Disabled -and -not $u.PasswordRequired -and $u.SID -notmatch '-(503|504)$') { $nopw += (Clip $u.Name 60) }
  }
  $admins = @()
  try {
    $group = (New-Object Security.Principal.SecurityIdentifier 'S-1-5-32-544').Translate([Security.Principal.NTAccount]).Value.Split('\')[-1]
    $members = @(([ADSI]"WinNT://./$group,group").psbase.Invoke('Members'))
    foreach ($m in $members) { $admins += (Clip ($m.GetType().InvokeMember('Name', 'GetProperty', $null, $m, $null)) 60) }
  } catch {}
  [ordered]@{
    admins = $admins
    no_password_allowed = $nopw
    guest = $guest
    autologin = ((Reg 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon' 'AutoAdminLogon') -eq '1')
    uac = ((Reg 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' 'EnableLUA') -ne 0)
  }
}

$RemoteRe = 'anydesk|teamviewer|rustdesk|ultraviewer|ammyy|supremo|splashtop|remote utilities|getscreen|logmein|aeroadmin|zoho assist|screenconnect|connectwise|atera|dwservice|parsec|realvnc|tightvnc|ultravnc'
function Installed-Programs {
  $keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
  @(Get-ItemProperty $keys -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName } | ForEach-Object { [string]$_.DisplayName })
}
function Check-Remote {
  $rdp = ((Reg 'HKLM:\System\CurrentControlSet\Control\Terminal Server' 'fDenyTSConnections') -eq 0)
  $nla = Reg 'HKLM:\System\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp' 'UserAuthentication'
  $smb1 = $null
  if ($IsAdmin) { $c = Try-Get { Get-SmbServerConfiguration }; if ($c) { $smb1 = [bool]$c.EnableSMB1Protocol } }
  if ($null -eq $smb1) {
    if ((Reg 'HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters' 'SMB1') -eq 1) { $smb1 = $true }
    elseif (-not (Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Services\mrxsmb10')) { $smb1 = $false }
  }
  $names = @(Installed-Programs) + @(Get-Process | ForEach-Object { $_.ProcessName })
  $tools = @($names | Where-Object { $_ -match $RemoteRe } | ForEach-Object { Clip $_ 80 } | Sort-Object -Unique | Select-Object -First 20)
  [ordered]@{ rdp = $rdp; rdp_nla = $(if ($null -eq $nla) { $null } else { $nla -eq 1 }); smb1 = $smb1; tools = $tools }
}

function Check-Ports {
  $procs = @{}; Get-Process | ForEach-Object { $procs[[int]$_.Id] = $_.ProcessName }
  $list = @(Try-Get { Get-NetTCPConnection -State Listen } | Where-Object { $_ } | ForEach-Object {
    [ordered]@{ port = [int]$_.LocalPort; addr = Clip $_.LocalAddress 45; process = Clip $procs[[int]$_.OwningProcess] 60 }
  } | Sort-Object { "$($_.port) $($_.addr)" } -Unique | Select-Object -First 300)
  [ordered]@{ listening = $list }
}

function Check-Startup {
  $items = @()
  $runKeys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run', 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run', 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run', 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce'
  foreach ($k in $runKeys) {
    $p = Try-Get { Get-ItemProperty -Path $k }
    if (-not $p) { continue }
    foreach ($prop in $p.PSObject.Properties) {
      if ($prop.Name -like 'PS*') { continue }
      $items += [ordered]@{ name = Clip $prop.Name 80; path = Clip $prop.Value 250; where = Clip ($k -replace '^HK(LM|CU):\\SOFTWARE\\', '') 80 }
    }
  }
  $shell = Try-Get { New-Object -ComObject WScript.Shell }
  foreach ($dir in @([Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('CommonStartup'))) {
    if (-not $dir -or -not (Test-Path $dir)) { continue }
    foreach ($f in Get-ChildItem $dir -File -ErrorAction SilentlyContinue) {
      if ($f.Name -eq 'desktop.ini') { continue }
      $target = $f.FullName
      if ($f.Extension -eq '.lnk' -and $shell) { $t = Try-Get { $shell.CreateShortcut($f.FullName).TargetPath }; if ($t) { $target = $t } }
      $items += [ordered]@{ name = Clip $f.BaseName 80; path = Clip $target 250; where = 'Startup folder' }
    }
  }
  foreach ($t in @(Try-Get { Get-ScheduledTask | Where-Object { $_.TaskPath -notlike '\Microsoft\*' -and $_.State -ne 'Disabled' } })) {
    if (-not $t) { continue }
    $a = @($t.Actions)[0]
    $exec = if ($a -and $a.Execute) { "$($a.Execute) $($a.Arguments)" } else { '' }
    $items += [ordered]@{ name = Clip $t.TaskName 80; path = Clip $exec 250; where = 'Scheduled task' }
  }
  [ordered]@{ items = @($items | Select-Object -First 200) }
}

$BuiltinExt = 'ghbmnnjooekpmoecnnnilnnbdlolhkhi nmmhkkegccagdldgiimedpiccmgmieda pkedcjkdefgpdelpbcmbmeomcjbeemfm aapocclcgogkmnckokdopfmhonfmgoek apdfllckaahabafndbhieahigkjlhalf blpcfgokakmgnkcojhhkbfbldkacnbeo felcaaldnbdncclmgdcncolpebgiejap pjkljhegncpnkpknbcohdijeoejaedia aohghmighlieiainnegkcijnfilokake mhjfbmdgcfjbbpaeojofohoefgiehjai jmjflgjpcpepeafmmgdpfkogkghcpiha'
function Check-Browser {
  $roots = @(@('chrome', 'Google\Chrome\User Data'), @('edge', 'Microsoft\Edge\User Data'), @('brave', 'BraveSoftware\Brave-Browser\User Data'))
  $ext = @()
  foreach ($r in $roots) {
    $base = Join-Path $env:LOCALAPPDATA $r[1]
    if (-not (Test-Path $base)) { continue }
    foreach ($dir in Get-ChildItem -Path $base -Directory -ErrorAction SilentlyContinue) {
      $e = Join-Path $dir.FullName 'Extensions'
      if (-not (Test-Path $e)) { continue }
      foreach ($x in Get-ChildItem $e -Directory -ErrorAction SilentlyContinue) {
        if ($BuiltinExt.Contains($x.Name)) { continue }
        $ver = Get-ChildItem $x.FullName -Directory -ErrorAction SilentlyContinue | Select-Object -Last 1
        $name = ''
        if ($ver) {
          $m = Try-Get { Get-Content -Raw -Encoding UTF8 (Join-Path $ver.FullName 'manifest.json') | ConvertFrom-Json }
          $name = [string]$m.name
          if ($name -match '^__MSG_(.+)__$') {
            $key = $Matches[1]
            foreach ($loc in 'en', 'en_US', 'en_GB') {
              $msg = Try-Get { Get-Content -Raw -Encoding UTF8 (Join-Path $ver.FullName "_locales\$loc\messages.json") | ConvertFrom-Json }
              if ($msg) { $hit = $msg.PSObject.Properties | Where-Object { $_.Name -ieq $key } | Select-Object -First 1; if ($hit) { $name = [string]$hit.Value.message; break } }
            }
          }
        }
        $ext += [ordered]@{ browser = $r[0]; id = $x.Name; name = Clip $name 80 }
      }
    }
  }
  [ordered]@{ extensions = @($ext | Sort-Object { "$($_.browser)$($_.id)" } -Unique | Select-Object -First 150) }
}

function Default-Route {
  $r = Try-Get { Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction Stop | Sort-Object RouteMetric | Select-Object -First 1 }
  $r
}

function Check-Network {
  $route = Default-Route
  $dns = @()
  if ($route) { $dns = @(Try-Get { (Get-DnsClientServerAddress -InterfaceIndex $route.ifIndex -AddressFamily IPv4).ServerAddresses } | Where-Object { $_ } | Select-Object -First 6) }
  $ssid = ''; $auth = ''
  $w = Try-Get { netsh wlan show interfaces 2>$null }
  foreach ($line in @($w)) {
    if ($line -match '^\s*SSID\s*:\s*(.+)$') { $ssid = $Matches[1].Trim() }
    elseif ($line -match ':\s*(Open|WEP|Shared|WPA-Personal|WPA2-Personal|WPA3-Personal|WPA2-Enterprise|WPA3-Enterprise|WPA-Enterprise|WPA3-SAE|WPA2|WPA3|WPA)\s*$') { if (-not $auth) { $auth = $Matches[1] } }
  }
  $hosts = @()
  $hf = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
  foreach ($line in @(Try-Get { Get-Content $hf })) {
    $l = ($line -replace '#.*$', '').Trim()
    if (-not $l) { continue }
    $parts = $l -split '\s+'
    for ($i = 1; $i -lt $parts.Count; $i++) { if ($parts[$i] -ne 'localhost') { $hosts += [ordered]@{ host = Clip $parts[$i] 120; ip = Clip $parts[0] 45 } } }
  }
  $is = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
  $proxy = ''
  if ((Reg $is 'ProxyEnable') -eq 1) { $proxy = [string](Reg $is 'ProxyServer') }
  $pac = [string](Reg $is 'AutoConfigURL')
  if (-not $proxy -and $pac) { $proxy = $pac }
  [ordered]@{ gateway = $(if ($route) { [string]$route.NextHop } else { '' }); dns = $dns; ssid = Clip $ssid 64; wifi_auth = Clip $auth 40; hosts = @($hosts | Select-Object -First 100); proxy = Clip ($proxy -replace '://[^@/]*@', '://') 200 }
}

function Find-Tool([string]$name, [string[]]$extra) {
  $c = Get-Command $name -ErrorAction SilentlyContinue
  if ($c) { return $c.Source }
  foreach ($p in $extra) { if ($p -and (Test-Path $p)) { return $p } }
  return $null
}

function Check-Lan {
  $route = Default-Route
  $me = $null; $gw = ''
  if ($route) {
    $gw = [string]$route.NextHop
    $me = Try-Get { (Get-NetIPAddress -InterfaceIndex $route.ifIndex -AddressFamily IPv4 | Select-Object -First 1).IPAddress }
  }
  # For tests only: pretend to be at this address (still only private or loopback ranges).
  if ($env:ARMOR_LAN_SELF) { $me = $env:ARMOR_LAN_SELF; $gw = [string]$env:ARMOR_LAN_GATEWAY }
  $ok = $me -match '^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)' -or ($env:ARMOR_LAN_SELF -and $me -match '^127\.')
  if (-not $ok) { return [ordered]@{ tool = 'none'; subnet = ''; devices = @(); skipped = 'not_private' } }
  $prefix = $me.Substring(0, $me.LastIndexOf('.'))
  $subnet = "$prefix.0/24"
  $candidates = @{}
  $tool = 'native'
  $nmap = Find-Tool 'nmap' @("${env:ProgramFiles(x86)}\Nmap\nmap.exe", "$env:ProgramFiles\Nmap\nmap.exe")
  $open = @{}
  if ($nmap) {
    $tool = 'nmap ' + ((& $nmap --version 2>$null | Select-Object -First 1) -replace '^Nmap version (\S+).*$', '$1')
    foreach ($line in @(& $nmap -sn -n -T4 $subnet -oG - 2>$null)) { if ($line -match '^Host: (\S+) .*Status: Up') { $candidates[$Matches[1]] = $true } }
  } else {
    $pings = @()
    for ($i = 1; $i -le 254; $i++) { $p = New-Object System.Net.NetworkInformation.Ping; $pings += @{ ip = "$prefix.$i"; task = $p.SendPingAsync("$prefix.$i", 1000) } }
    try { [Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]@($pings | ForEach-Object { $_.task }), 5000) | Out-Null } catch {}
    foreach ($x in $pings) { if ($x.task.IsCompleted -and -not $x.task.IsFaulted -and $x.task.Result.Status -eq 'Success') { $candidates[$x.ip] = $true } }
  }
  $macs = @{}
  foreach ($n in @(Try-Get { Get-NetNeighbor -AddressFamily IPv4 } | Where-Object { $_ -and $_.State -notin @('Unreachable', 'Incomplete') -and $_.LinkLayerAddress -and $_.LinkLayerAddress -ne '00-00-00-00-00-00' -and $_.LinkLayerAddress -ne 'FF-FF-FF-FF-FF-FF' })) {
    if ($n.IPAddress.StartsWith("$prefix.")) { $macs[$n.IPAddress] = ($n.LinkLayerAddress -replace '-', ':').ToLower(); $candidates[$n.IPAddress] = $true }
  }
  if ($gw -and $gw.StartsWith("$prefix.")) { $candidates[$gw] = $true }
  if (-not $env:ARMOR_LAN_SELF -and $route) { $mine = Try-Get { (Get-NetAdapter -InterfaceIndex $route.ifIndex).MacAddress }; if ($mine) { $macs[$me] = ($mine -replace '-', ':').ToLower() } }
  $hosts = @($candidates.Keys | Where-Object { $_ -ne $me } | Sort-Object { [int]($_.Split('.')[-1]) } | Select-Object -First 254)
  if ($nmap -and $hosts.Count) {
    foreach ($line in @(& $nmap -n -Pn -sT -T4 --max-retries 1 --host-timeout 30s -p ($LanPorts -join ',') --open -oG - @hosts 2>$null)) {
      if ($line -match '^Host: (\S+) .*Ports: (.+)$') {
        $ip = $Matches[1]
        $open[$ip] = @(($Matches[2] -split ',\s*') | Where-Object { $_ -match '^\s*(\d+)/open' } | ForEach-Object { [int](($_ -split '/')[0].Trim()) })
      }
    }
  } elseif ($hosts.Count) {
    $tries = @()
    foreach ($h in $hosts) { foreach ($port in $LanPorts) { $c = New-Object Net.Sockets.TcpClient; $tries += @{ ip = $h; port = $port; client = $c; task = $c.ConnectAsync($h, $port) } } }
    try { [Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]@($tries | ForEach-Object { $_.task }), 2500) | Out-Null } catch {}
    foreach ($t in $tries) {
      if ($t.task.IsCompleted -and -not $t.task.IsFaulted -and $t.client.Connected) { if (-not $open[$t.ip]) { $open[$t.ip] = @() }; $open[$t.ip] += $t.port }
      try { $t.client.Close() } catch {}
    }
  }
  $devices = @()
  foreach ($ip in @(@($me) + $hosts)) {
    $devices += [ordered]@{ ip = $ip; mac = [string]$macs[$ip]; ports = @($open[$ip] | Where-Object { $_ } | Sort-Object -Unique); gateway = ($ip -eq $gw); self = ($ip -eq $me) }
  }
  [ordered]@{ tool = Clip $tool 30; subnet = $subnet; devices = $devices }
}

function Check-Malware {
  $o = [ordered]@{ tool = ''; scanned = $false; note = ''; threats = @() }
  $mp = Try-Get { Get-MpComputerStatus }
  if (-not ($mp -and $mp.AMServiceEnabled)) { $o.note = 'defender_off'; return $o }
  $o.tool = 'Microsoft Defender'
  if ($Script:Scan) {
    if ($IsAdmin) { Try-Get { Start-MpScan -ScanType QuickScan } | Out-Null; $o.scanned = $true } else { $o.note = 'needs_admin' }
  } else { $o.note = 'recent_detections' }
  $since = (Get-Date).AddDays(-30)
  $names = @{}; foreach ($t in @(Try-Get { Get-MpThreat })) { if ($t) { $names[[string]$t.ThreatID] = [string]$t.ThreatName } }
  $o.threats = @(Try-Get { Get-MpThreatDetection } | Where-Object { $_ -and $_.InitialDetectionTime -gt $since } | ForEach-Object {
    [ordered]@{ name = Clip $names[[string]$_.ThreatID] 80; path = Clip (@($_.Resources)[0] -replace '^file:_', '') 200; when = Clip $_.InitialDetectionTime 30 }
  } | Select-Object -First 50)
  $o
}

$WebPatterns = @(
  @{ rule = 'armor_php_eval_decode'; re = 'eval\s*\(\s*(base64_decode|gzinflate|gzuncompress|str_rot13)\s*\(' },
  @{ rule = 'armor_php_exec_request'; re = '(assert|eval|system|passthru|shell_exec|exec|popen|proc_open)\s*\(\s*\$_(GET|POST|REQUEST|COOKIE)' },
  @{ rule = 'armor_shell_names'; re = '(c99shell|r57shell|FilesMan|b374k|IndoXploit|wso_version|Alfa-?Shell)' }
)
function Check-Web {
  $roots = @('C:\inetpub\wwwroot', 'C:\xampp\htdocs', 'C:\wamp64\www', 'C:\wamp\www', 'C:\laragon\www') | Where-Object { Test-Path $_ }
  $files = @($roots | ForEach-Object { Get-ChildItem $_ -Recurse -File -Include *.php, *.phtml, *.php5, *.inc, *.aspx, *.asp, *.jsp -ErrorAction SilentlyContinue } | Where-Object { $_.Length -lt 2MB } | Select-Object -First 20000)
  $hits = @()
  foreach ($p in $WebPatterns) {
    $found = @($files | Select-String -Pattern $p.re -List -ErrorAction SilentlyContinue)
    foreach ($f in $found) { $hits += [ordered]@{ path = Clip $f.Path 200; rule = $p.rule } }
  }
  [ordered]@{ tool = 'Select-String'; roots = @($roots); files_checked = $files.Count; suspicious = @($hits | Select-Object -First 50) }
}

function Check-Osquery {
  $q = Find-Tool 'osqueryi' @("$env:ProgramFiles\osquery\osqueryi.exe")
  if (-not $q) { return [ordered]@{ installed = $false } }
  $rows = @(Try-Get { & $q --json "SELECT name, pid FROM processes WHERE on_disk = 0 AND path != '' LIMIT 30" | ConvertFrom-Json })
  [ordered]@{ installed = $true; version = Clip ((& $q --version) -replace '^.* ', '') 20; no_disk = @($rows | Where-Object { $_ } | ForEach-Object { [ordered]@{ name = Clip $_.name 60; pid = Clip $_.pid 10 } }) }
}

function Check-Containers {
  $d = Find-Tool 'docker' @()
  if (-not $d) { return [ordered]@{ docker = $false } }
  $images = @(Try-Get { & $d image ls --format '{{.Repository}}:{{.Tag}}' 2>$null } | Where-Object { $_ -and $_ -notmatch '<none>' })
  if ($LASTEXITCODE -ne 0) { return [ordered]@{ docker = $false } }
  $tr = @()
  $trivy = Find-Tool 'trivy' @()
  if ($trivy) {
    foreach ($img in $images | Select-Object -First 3) {
      $j = Try-Get { (& $trivy image --quiet --scanners vuln --severity HIGH,CRITICAL --format json $img 2>$null) -join "`n" }
      if ($j) { $tr += [ordered]@{ image = Clip $img 100; critical = ([regex]::Matches($j, '"Severity":\s*"CRITICAL"')).Count; high = ([regex]::Matches($j, '"Severity":\s*"HIGH"')).Count } }
    }
  }
  [ordered]@{ docker = $true; images = $images.Count; trivy = $tr }
}

function Check-Server {
  $svc = { param($n) $s = Get-Service -Name $n -ErrorAction SilentlyContinue; if ($s) { [ordered]@{ installed = $true; running = ($s.Status -eq 'Running') } } else { [ordered]@{ installed = $false; running = $false } } }
  [ordered]@{ wazuh = (& $svc 'WazuhSvc'); crowdsec = (& $svc 'crowdsec'); suricata = (& $svc 'suricata') }
}

function Tool-Versions {
  $t = [ordered]@{}
  $mp = Try-Get { Get-MpComputerStatus }
  if ($mp -and $mp.AMProductVersion) { $t['defender'] = Clip $mp.AMProductVersion 30 }
  $n = Find-Tool 'nmap' @("${env:ProgramFiles(x86)}\Nmap\nmap.exe", "$env:ProgramFiles\Nmap\nmap.exe"); if ($n) { $t['nmap'] = 'yes' }
  if (Find-Tool 'osqueryi' @("$env:ProgramFiles\osquery\osqueryi.exe")) { $t['osquery'] = 'yes' }
  if (Find-Tool 'trivy' @()) { $t['trivy'] = 'yes' }
  if (Find-Tool 'docker' @()) { $t['docker'] = 'yes' }
  if (Get-Service -Name 'WazuhSvc' -ErrorAction SilentlyContinue) { $t['wazuh'] = 'yes' }
  $t
}

$NeedsAdmin = @{ disk = 'needs_admin_for_bitlocker'; malware = 'needs_admin_for_scan' }

# ---------- run one job ----------

function Run-Job($job, [string]$token) {
  $started = Get-Date
  $Script:Scan = [bool]$job.scan
  $checks = [ordered]@{}
  foreach ($c in @($job.checks)) {
    if ($Known -notcontains $c) { continue }
    Say "  checking: $c"
    if (-not $IsAdmin -and $NeedsAdmin.ContainsKey($c) -and ($c -ne 'malware' -or $Script:Scan)) { $Script:Skipped[$c] = $NeedsAdmin[$c] }
    $fn = 'Check-' + $c.Substring(0, 1).ToUpper() + $c.Substring(1)
    try { $checks[$c] = & $fn } catch { Write-Verbose "$c failed: $($_.Exception.Message)" }
  }
  $report = [ordered]@{ v = 1; helper = $Version; os = 'windows'; admin = $IsAdmin; checks = $checks; skipped = $Script:Skipped; tools = (Tool-Versions); took_ms = [int]((Get-Date) - $started).TotalMilliseconds }
  if ($env:ARMOR_SAVE) { ConvertTo-Json -InputObject @{ job = $job.id; report = $report } -Depth 10 -Compress | Set-Content -Path $env:ARMOR_SAVE -Encoding UTF8 }
  $r = Invoke-Armor 'POST' '/helper/report' @{ job = [string]$job.id; report = $report } $token
  if ($r.Status -ne 200) { Say "Armor: the result could not be sent (HTTP $($r.Status)) $($r.Json.error)" 'Red'; return $false }
  $c = $r.Json.counts
  Say ''
  Say ("Done. Serious: {0}   To fix: {1}   Good to know: {2}" -f $c.danger, $c.warn, $c.info) 'Cyan'
  foreach ($f in @($r.Json.findings)) {
    if (-not $f) { continue }
    switch ($f.level) { 'danger' { Say "  [!!] $($f.title.en)" 'Red' } 'warn' { Say "  [! ] $($f.title.en)" 'Yellow' } default { Say "  [i ] $($f.title.en)" } }
  }
  Say ''
  Say "See every result and how to fix it in your Armor console: $Console"
  return $true
}

# ---------- watching: a scheduled task that asks Armor for work ----------

function Install-Watch([string]$token) {
  New-Item -ItemType Directory -Force -Path $StateDir | Out-Null
  Set-Content -Path (Join-Path $StateDir 'key') -Value $token -Encoding ASCII
  Set-Content -Path (Join-Path $StateDir 'api') -Value $Api -Encoding ASCII
  Copy-Item -Path $PSCommandPath -Destination (Join-Path $StateDir 'armor.ps1') -Force
  $ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
  $action = New-ScheduledTaskAction -Execute $ps -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -Poll' -f (Join-Path $StateDir 'armor.ps1'))
  $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Minutes 30)
  $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1)
  if ($IsAdmin) {
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null
  } else {
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
  }
  Say 'Armor will check this PC once a day and whenever you ask from the console.' 'Cyan'
  Say ('To stop: powershell -ExecutionPolicy Bypass -File "{0}" -Uninstall' -f (Join-Path $StateDir 'armor.ps1'))
}

function Remove-Watch {
  $key = Join-Path $StateDir 'key'
  if (Test-Path $key) {
    $token = (Get-Content $key -Raw).Trim()
    $a = Join-Path $StateDir 'api'; if (Test-Path $a) { $Script:Api = (Get-Content $a -Raw).Trim() }
    Invoke-Armor 'POST' '/helper/bye' $null $token | Out-Null
  }
  Try-Get { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false } | Out-Null
  if (Test-Path $StateDir) { Remove-Item -Recurse -Force $StateDir }
  Say 'Armor: removed. Nothing of Armor is left on this PC.' 'Cyan'
}

# ---------- main ----------

if ($Uninstall) { Remove-Watch; exit 0 }

if ($Poll) {
  $keyFile = Join-Path $StateDir 'key'
  if (-not (Test-Path $keyFile)) { exit 0 }
  $lock = Join-Path $StateDir 'lock'
  if ((Test-Path $lock) -and ((Get-Item $lock).LastWriteTime -gt (Get-Date).AddHours(-2))) { exit 0 }
  Set-Content -Path $lock -Value $PID
  try {
    $token = (Get-Content $keyFile -Raw).Trim()
    $apiFile = Join-Path $StateDir 'api'; if (Test-Path $apiFile) { $Api = (Get-Content $apiFile -Raw).Trim() }
    $r = Invoke-Armor 'GET' '/helper/job' $null $token
    if ($r.Status -eq 401) { Remove-Item $lock -ErrorAction SilentlyContinue; Remove-Watch; exit 0 }
    if ($r.Status -ne 200 -or -not $r.Json.job) { exit 0 }
    Add-Content -Path (Join-Path $StateDir 'log.txt') -Value ("{0} job {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm'), $r.Json.job.id)
    if (Run-Job $r.Json.job $token) { exit 0 } else { exit 3 }
  } finally { Remove-Item $lock -ErrorAction SilentlyContinue }
}

$clean = ($Code.ToUpper() -replace '[^A-Z0-9]', '')
if ($clean.Length -ne 8) { Write-Host 'Armor: run the command exactly as the console shows it (it carries your code).' -ForegroundColor Red; exit 64 }

$osName = Try-Get { (Get-CimInstance Win32_OperatingSystem).Caption }
Say ''
Say "Armor device check $Version for $osName on $env:COMPUTERNAME" 'Cyan'
Say 'It reads settings and lists on this PC and your network, and sends the facts to your Armor account.'
Say 'It does not change anything, read your files or passwords, or run commands sent from outside.'
if (-not $IsAdmin) { Say 'Tip: open PowerShell "as administrator" for the full check (some settings need it).' 'Yellow' }
if ($Watch) { Say 'It will also stay and check this PC once a day (you can stop it any time).' }
if (-not $Yes -and [Environment]::UserInteractive -and -not [Console]::IsInputRedirected) {
  $ans = Read-Host 'Start? [Y/n]'
  if ($ans -match '^[nN]') { Say 'Stopped. Nothing was sent.'; exit 0 }
}

$pair = Invoke-Armor 'POST' '/helper/pair' ([ordered]@{ code = $clean; os = 'windows'; name = (Clip $env:COMPUTERNAME 60); os_version = (Clip $osName 80); helper = $Version; admin = $IsAdmin })
if ($pair.Status -ne 201) {
  switch ($pair.Json.error) {
    'bad_code' { Write-Host 'Armor: this code is used or expired. Make a new one in the console.' -ForegroundColor Red }
    'wrong_os' { Write-Host 'Armor: this code was made for another system. Pick Windows in the console.' -ForegroundColor Red }
    $null { Write-Host "Armor: could not reach Armor ($($pair.Error)). Check the internet and try again." -ForegroundColor Red }
    default { Write-Host "Armor: pairing failed ($($pair.Json.error))." -ForegroundColor Red }
  }
  exit 2
}
Say 'Paired with your Armor account. Checking...'
if (-not (Run-Job $pair.Json.job $pair.Json.token)) { exit 3 }
if ($Watch) { Install-Watch $pair.Json.token }
exit 0
