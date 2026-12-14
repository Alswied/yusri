# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Makes this Windows computer an AI server for Yusri, after asking before each step. Run in PowerShell as administrator:
#   powershell -ExecutionPolicy Bypass -File ai-server.ps1 192.168.1.5     Yusri's computer's address
#   powershell -ExecutionPolicy Bypass -File ai-server.ps1 -Off            switch everything back off, as it was
# Add -Yes to answer every question with yes. Yusri serves this script too, so the AI server needs only one line
# (shown on Yusri's AI model page, under Set up an AI server).

param(
    [string]$Address = "",
    [switch]$Off,
    [switch]$Yes
)

$ErrorActionPreference = "Stop"
$Port = 11434
$Model = if ($env:YUSRI_MODEL) { $env:YUSRI_MODEL } else { "qwen3.5:4b" }
$RuleName = "Ollama for Yusri"
$State = Join-Path $env:LOCALAPPDATA "yusri-ai-server.json"

function Ask([string]$Question) {
    if ($Yes) { return $true }
    $answer = Read-Host "$Question [y/N]"
    return $answer -match '^(y|yes|j|ja)$'
}

function Stop-With([string]$Message) {
    Write-Host "ai-server: $Message" -ForegroundColor Red
    exit 2
}

# Only an IPv4 address on the home network: 10/8, 172.16/12, 192.168/16 or 100.64/10. Never a public one, because this
# address is the only one the firewall lets reach Ollama, which has no password.
function Test-HomeAddress([string]$Text) {
    $ip = $null
    if (-not [System.Net.IPAddress]::TryParse($Text, [ref]$ip)) { return $false }
    if ($ip.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) { return $false }
    if ($Text -notmatch '^\d{1,3}(\.\d{1,3}){3}$') { return $false }
    $b = $ip.GetAddressBytes()
    return ($b[0] -eq 10) -or ($b[0] -eq 192 -and $b[1] -eq 168) -or ($b[0] -eq 172 -and $b[1] -ge 16 -and $b[1] -le 31) -or
           ($b[0] -eq 100 -and $b[1] -ge 64 -and $b[1] -le 127)
}

function Test-Admin {
    $me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    return $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if ($Off) {
    if (-not (Test-Path $State)) { Stop-With "nothing to switch off: this computer wasn't set up by this script" }
    $saved = Get-Content $State -Raw | ConvertFrom-Json
    if (-not (Ask "Stop Ollama listening on the network and remove the firewall rule for $($saved.Address)?")) { exit 0 }
    if ($saved.OldHost -and $saved.OldHost -notmatch '^(0\.0\.0\.0|:|\[::\]|\*)') {
        [Environment]::SetEnvironmentVariable("OLLAMA_HOST", $saved.OldHost, "User")
    } else {
        [Environment]::SetEnvironmentVariable("OLLAMA_HOST", $null, "User")
    }
    if (Test-Admin) {
        Remove-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue
    } else {
        Write-Host "Run this as administrator to remove the firewall rule '$RuleName' too."
    }
    Remove-Item $State
    Write-Host "Done. Quit Ollama in the tray and open it again, so it listens only on this computer."
    Write-Host "On Yusri's AI model page, choose This computer."
    exit 0
}

if (-not $Address) { Stop-With "give Yusri's computer's address, such as: ai-server.ps1 192.168.1.5" }
if (-not (Test-HomeAddress $Address)) {
    Stop-With "$Address is not an address on a home network (such as 192.168.x.x or 10.x.x.x), so it is refused"
}
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Stop-With "Ollama isn't installed. Download it from https://ollama.com/download, open it once, then run this again"
}

# What was there before is saved first, once: a second run keeps the first run's old value.
if (Test-Path $State) {
    $oldHost = (Get-Content $State -Raw | ConvertFrom-Json).OldHost
} else {
    $oldHost = [Environment]::GetEnvironmentVariable("OLLAMA_HOST", "User")
    if ($oldHost -match '^(0\.0\.0\.0|:|\[::\]|\*)') { $oldHost = $null }  # already open to the network: -Off closes it
}
@{ Address = $Address; OldHost = $oldHost } | ConvertTo-Json | Set-Content $State

if (Ask "Let Ollama listen on the network (OLLAMA_HOST=0.0.0.0:$Port for your user)?") {
    [Environment]::SetEnvironmentVariable("OLLAMA_HOST", "0.0.0.0:$Port", "User")
    Write-Host "Quit Ollama in the tray and open it again."
}

if (Test-Admin) {
    if (Ask "Let only $Address reach Ollama's port $Port through Windows Defender Firewall?") {
        Remove-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue
        New-NetFirewallRule -DisplayName $RuleName -Direction Inbound -Protocol TCP -LocalPort $Port -RemoteAddress $Address -Action Allow | Out-Null
        Write-Host "If Windows asks whether Ollama may use the network, choose Cancel: this rule already lets Yusri in."
    }
} else {
    Write-Host "Not run as administrator, so the firewall rule was skipped. Run this again as administrator to add it."
}

if (Ask "Download the model $Model (about 3 GB)?") {
    & ollama pull $Model
}

$me = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1).IPAddress
Write-Host ""
Write-Host "Done. In Yusri, on the AI model page, tap Find AI servers, or type this address and tap Check:"
Write-Host "    $(if ($me) { $me } else { '(run ipconfig and take the IPv4 address)' })"
Write-Host "To switch it all off again, paste the Switch it off line from that page."
