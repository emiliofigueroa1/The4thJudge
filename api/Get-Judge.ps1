# PowerShell 7. The local certificate is trusted only for this request.
[CmdletBinding()]
param([string]$Path = '/api/v1/fights?limit=3')
$ErrorActionPreference = 'Stop'
if ($Path -notmatch '^/(api/v1/[a-zA-Z0-9_./%?&=+~-]+|openapi\.json)$' -or $Path.Contains('..')) {
    throw 'Use a relative API path and encode spaces as %20.'
}
$runtime = Join-Path (Split-Path -Parent $PSScriptRoot) 'runtime'
$token = (Get-Content -LiteralPath (Join-Path $runtime 'token') -Raw).Trim()
if ($token -notmatch '^[a-zA-Z0-9._~+/=-]{32,}$') { throw 'Invalid token format' }
$certificate = Join-Path $runtime 'tls.crt'
$binary = if ($IsWindows) { 'curl.exe' } else { 'curl' }
$executable = (Get-Command -CommandType Application -Name $binary | Select-Object -First 1).Source
# Keep secrets off the command line. Disable curlrc, URL globbing, proxies and redirects.
$payload = "Authorization: Bearer $token" | & $executable --disable --silent --show-error --fail --globoff --max-time 20 --noproxy '*' --cacert $certificate --header '@-' "https://127.0.0.1:8443$Path"
if ($LASTEXITCODE -ne 0) { throw "Read failed with curl exit code $LASTEXITCODE." }
($payload -join [Environment]::NewLine) | ConvertFrom-Json -Depth 32
