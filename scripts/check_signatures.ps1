<#
.SYNOPSIS
Fail unless every file given carries a good signature of the publisher.

.DESCRIPTION
usage: check_signatures.ps1 <file>[, <file>...] [-Publisher <name>]

CI runs it on the installer and the app of a release, on a machine other
than the one that signed them, before the release is published
(.github/workflows/build-installers.yml, check-signed-windows). Three things
have to hold, and Windows itself judges only the first:

- The signature is good: the file is as it was signed, and the certificate
  leads to a root this Windows trusts.
- It is the publisher's. A file somebody else signed is as good to Windows.
- It has a time stamp. The certificates of Azure Artifact Signing last three
  days. Without a time stamp a signature is good on the day of the release,
  when this check runs, and bad for every player from the fourth day on.
#>
param(
    [Parameter(Mandatory)][string[]]$Path,
    [string]$Publisher = 'FlatMap IT Pty Ltd'
)
$ErrorActionPreference = 'Stop'
$faults = @()
foreach ($file in $Path) {
    $signature = Get-AuthenticodeSignature -FilePath $file
    $signer = if ($signature.SignerCertificate) {
        $signature.SignerCertificate.GetNameInfo('SimpleName', $false)
    }
    "${file}: $($signature.Status), signed by '$signer', time stamp by '$($signature.TimeStamperCertificate.Subject)'"
    if ($signature.Status -ne 'Valid') {
        $faults += "${file}: the signature is not good: $($signature.StatusMessage)"
    }
    if ($signer -cne $Publisher) {
        $faults += "${file}: signed by '$signer', not by '$Publisher'"
    }
    if (-not $signature.TimeStamperCertificate) {
        $faults += "${file}: the signature has no time stamp"
    }
}
# On lines of their own: PowerShell wraps and colours the text of an error
$faults
if ($faults) { throw "$($faults.Count) fault(s) in the signatures, listed above" }
