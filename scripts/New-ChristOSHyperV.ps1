[CmdletBinding()]
param(
    [string]$IsoPath = (Join-Path $PSScriptRoot '..\output\christos-alpha-amd64.iso'),
    [string]$VmPath = (Join-Path $PSScriptRoot '..\output\Hyper-V'),
    [switch]$Start
)

$ErrorActionPreference = 'Stop'
$name = 'ChristOS Alpha'
$expectedHash = 'f59bb599aae8b1ac7abf81e9ba19118219a3e770a414055f5b3592f67b0e0cd7'
$isoUrl = 'https://github.com/thediamondsaint/ChristOS/releases/download/v0.1.0-alpha.2/christos-alpha-amd64.iso'
$iso = [IO.Path]::GetFullPath($IsoPath)
$folder = [IO.Path]::GetFullPath($VmPath)
$disk = Join-Path $folder 'ChristOS-5GiB.vhdx'

Import-Module Hyper-V
Get-VMHost | Out-Null
New-Item -ItemType Directory -Path (Split-Path -Parent $iso) -Force | Out-Null
Start-Transcript -Path (Join-Path (Split-Path -Parent $iso) 'hyper-v-setup.log') -Append | Out-Null

try {
    if (-not (Test-Path -LiteralPath $iso -PathType Leaf)) {
        $partial = "$iso.part"
        & curl.exe --fail --show-error --silent --location --continue-at - --output $partial $isoUrl
        if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash -ne $expectedHash) {
            throw "The ChristOS ISO download could not be verified. Check $isoUrl."
        }
        Move-Item -LiteralPath $partial -Destination $iso
    }
    if ((Get-FileHash -LiteralPath $iso -Algorithm SHA256).Hash -ne $expectedHash) {
        throw "The ISO at $iso does not match the ChristOS v0.1.0-alpha.2 release."
    }

    $vm = Get-VM -Name $name -ErrorAction SilentlyContinue
    if ($null -eq $vm) {
        New-Item -ItemType Directory -Path $folder -Force | Out-Null
        if (Test-Path -LiteralPath $disk) {
            throw "A virtual disk already exists at $disk. Choose a different -VmPath to create a fresh VM."
        }
        $options = @{
            Name = $name
            Generation = 2
            MemoryStartupBytes = 2GB
            NewVHDPath = $disk
            NewVHDSizeBytes = 5GB
            Path = $folder
        }
        $defaultSwitch = Get-VMSwitch -Name 'Default Switch' -ErrorAction SilentlyContinue
        if ($null -ne $defaultSwitch) {
            $options.SwitchName = $defaultSwitch.Name
        }
        $vm = New-VM @options
        Set-VM -VM $vm -ProcessorCount 2 -AutomaticCheckpointsEnabled $false
    }

    $drives = @(Get-VMHardDiskDrive -VM $vm)
    if ($vm.Generation -ne 2 -or $drives.Count -ne 1 -or $drives[0].Path -ne $disk) {
        throw "A different VM named '$name' already exists. Rename it before continuing."
    }
    $vhd = Get-VHD -Path $disk
    if ($vhd.Size -ne 5GB) {
        throw "The existing ChristOS virtual disk does not have a 5 GiB capacity."
    }

    $dvd = Get-VMDvdDrive -VM $vm | Select-Object -First 1
    if ($vm.State -eq 'Off') {
        if ($null -eq $dvd) {
            $dvd = Add-VMDvdDrive -VM $vm -Path $iso -Passthru
        } else {
            Set-VMDvdDrive -VMDvdDrive $dvd -Path $iso
        }
        Set-VMFirmware -VM $vm -FirstBootDevice $dvd -EnableSecureBoot On -SecureBootTemplate MicrosoftUEFICertificateAuthority
        if ($Start) {
            Start-VM -VM $vm | Out-Null
        }
    } elseif ($null -eq $dvd -or $dvd.Path -ne $iso) {
        throw "Power off '$name' before changing its boot media."
    }

    Get-VM -Name $name | Select-Object Name, State, Generation, ProcessorCount
    $vhd | Select-Object Path, VhdType, Size
    Write-Host "Connect to '$name' in Hyper-V Manager. It boots from the live ISO."
} finally {
    Stop-Transcript | Out-Null
}
