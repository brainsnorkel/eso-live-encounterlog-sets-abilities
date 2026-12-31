<#
.SYNOPSIS
Fail unless every file given names its publisher, its product and its version.

.DESCRIPTION
usage: check_version_details.ps1 <version> <file>[, <file>...] [-Publisher <name>]

CI runs it on the app and the installer of every Windows build
(.github/workflows/build-installers.yml, build-windows). They are the details
Windows shows in a file's properties. Nothing else notices when they are
gone: up to 0.88.0 the app had none and the installer had no file version,
under a signature that was good, and the installer named another publisher
than its signature did (measured 2027-01-01).

- The company is the name the signature of a release carries.
- The product is ESO Log Tail, and the description is filled.
- The file version is the one given, as text and in the numbers a program
  reads.

The app gets its details from esolog-tail.spec, the installer from
installer/esolog-gui.iss. Inno Setup fills its texts up with spaces, which do
not count here.
#>
param(
    [Parameter(Mandatory)][string]$Version,
    [Parameter(Mandatory)][string[]]$Path,
    [string]$Publisher = 'FlatMap IT Pty Ltd',
    [string]$Product = 'ESO Log Tail'
)
$ErrorActionPreference = 'Stop'
$faults = @()
foreach ($file in $Path) {
    $details = (Get-Item -LiteralPath $file).VersionInfo
    $company, $name, $text, $what = $details.CompanyName, $details.ProductName,
        $details.FileVersion, $details.FileDescription | ForEach-Object { "$_".Trim() }
    $numbers = $details.FileVersionRaw
    "${file}: '$what', '$name' $text ($numbers) by '$company'"
    if ($company -cne $Publisher) {
        $faults += "${file}: its company is '$company', not '$Publisher'"
    }
    if ($name -cne $Product) {
        $faults += "${file}: its product is '$name', not '$Product'"
    }
    if (-not $what) {
        $faults += "${file}: it has no description"
    }
    if ($text -cne $Version -or "$numbers" -cne "$Version.0") {
        $faults += "${file}: its file version is '$text' ($numbers), not '$Version'"
    }
}
# On lines of their own: PowerShell wraps and colours the text of an error
$faults
if ($faults) { throw "$($faults.Count) fault(s) in the version details, listed above" }
