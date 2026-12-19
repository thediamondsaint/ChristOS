[CmdletBinding()]
param(
    [string]$IsoPath = (Join-Path $PSScriptRoot '..\output\christos-installable-amd64.iso'),
    [string]$VmPath = (Join-Path $env:LOCALAPPDATA 'ChristOS\Hyper-V'),
    [ValidatePattern('^v\d+\.\d+\.\d+-alpha\.\d+$')]
    [string]$ReleaseTag = 'v0.2.0-alpha.1',
    [switch]$BootDisk,
    [switch]$Start
)

$ErrorActionPreference = 'Stop'
$name = 'ChristOS Installable'
$releaseUrl = "https://github.com/thediamondsaint/ChristOS/releases/download/$ReleaseTag"
$isoUrl = "$releaseUrl/christos-alpha-amd64.iso"
$iso = [IO.Path]::GetFullPath($IsoPath)
$folder = [IO.Path]::GetFullPath($VmPath)
$disk = Join-Path $folder 'ChristOS-5GiB.vhdx'

Import-Module Hyper-V
Get-VMHost | Out-Null
New-Item -ItemType Directory -Path (Split-Path -Parent $iso) -Force | Out-Null
Start-Transcript -Path (Join-Path (Split-Path -Parent $iso) 'hyper-v-setup.log') -Append | Out-Null

try {
    if (-not $BootDisk) {
        $checksumPath = Join-Path (Split-Path -Parent $iso) "SHA256SUMS.$ReleaseTag"
        if (-not (Test-Path -LiteralPath $checksumPath -PathType Leaf)) {
            Invoke-WebRequest -UseBasicParsing -Uri "$releaseUrl/SHA256SUMS" -OutFile $checksumPath
        }
        $checksum = Get-Content -LiteralPath $checksumPath -TotalCount 1
        if ($checksum -notmatch '^([0-9a-f]{64})\s+\*?christos-alpha-amd64\.iso$') {
            throw "The $ReleaseTag checksum file is invalid."
        }
        $expectedHash = $Matches[1]
    }
    if (-not $BootDisk -and -not (Test-Path -LiteralPath $iso -PathType Leaf)) {
        $partial = "$iso.part"
        & curl.exe --fail --show-error --silent --location --continue-at - --output $partial $isoUrl
        if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash -ne $expectedHash) {
            throw "The ChristOS ISO download could not be verified. Check $isoUrl."
        }
        Move-Item -LiteralPath $partial -Destination $iso
    }
    if (-not $BootDisk -and (Get-FileHash -LiteralPath $iso -Algorithm SHA256).Hash -ne $expectedHash) {
        throw "The ISO at $iso does not match the ChristOS $ReleaseTag release."
    }

    $vm = Get-VM -Name $name -ErrorAction SilentlyContinue
    if ($null -eq $vm) {
        if ($BootDisk) {
            throw "Create and install '$name' before switching it to disk boot."
        }
        New-Item -ItemType Directory -Path $folder -Force | Out-Null
        if (Test-Path -LiteralPath $disk) {
            throw "A virtual disk already exists at $disk. Choose a different -VmPath to create a fresh VM."
        }
        New-VHD -Path $disk -SizeBytes 5GB -Fixed | Out-Null
        $options = @{
            Name = $name
            Generation = 2
            MemoryStartupBytes = 2GB
            VHDPath = $disk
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
        if ($BootDisk) {
            if ($null -ne $dvd) {
                Set-VMDvdDrive -VMDvdDrive $dvd -Path $null
            }
            $firstBootDevice = $drives[0]
        } else {
            if ($null -eq $dvd) {
                $dvd = Add-VMDvdDrive -VM $vm -Path $iso -Passthru
            } else {
                Set-VMDvdDrive -VMDvdDrive $dvd -Path $iso
            }
            $firstBootDevice = $dvd
        }
        Set-VMFirmware -VM $vm -FirstBootDevice $firstBootDevice -EnableSecureBoot On -SecureBootTemplate MicrosoftUEFICertificateAuthority
        if ($Start) {
            Start-VM -VM $vm | Out-Null
        }
    } elseif ($BootDisk -or $null -eq $dvd -or $dvd.Path -ne $iso) {
        throw "Power off '$name' before changing its boot media."
    }

    $vm = Get-VM -Name $name
    [pscustomobject]@{
        Name = $vm.Name
        State = $vm.State
        Generation = $vm.Generation
        ProcessorCount = $vm.ProcessorCount
        DiskPath = $vhd.Path
        DiskType = $vhd.VhdType
        DiskBytes = $vhd.Size
    }
    if ($BootDisk) {
        Write-Host "Connect to '$name' in Hyper-V Manager to boot the installed disk."
    } else {
        Write-Host "Connect to '$name' in Hyper-V Manager and choose Install ChristOS."
    }
} finally {
    Stop-Transcript | Out-Null
}
