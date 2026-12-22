param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("a", "b")]
    [string]$Service,

    [Parameter(Mandatory = $true)]
    [ValidateSet("down", "up", "latency", "error", "reset", "metrics-reset")]
    [string]$Action,

    [double]$Value = 0
)

$port = if ($Service -eq "a") { 8101 } else { 8102 }
$base = "http://localhost:$port"

switch ($Action) {
    "down" {
        Invoke-RestMethod -Method Post -Uri "$base/_admin/fault" `
            -ContentType "application/json" -Body '{"down":true}' | Out-Null
        Write-Host "[fault] service_$Service -> down=true"
    }
    "up" {
        Invoke-RestMethod -Method Post -Uri "$base/_admin/fault" `
            -ContentType "application/json" -Body '{"down":false}' | Out-Null
        Write-Host "[fault] service_$Service -> down=false"
    }
    "latency" {
        if ($Value -le 0) { $Value = 50 }
        $body = (@{ latency_ms = $Value } | ConvertTo-Json -Compress)
        Invoke-RestMethod -Method Post -Uri "$base/_admin/fault" `
            -ContentType "application/json" -Body $body | Out-Null
        Write-Host "[fault] service_$Service -> latency_ms=$Value"
    }
    "error" {
        if ($Value -le 0) { $Value = 1.0 }
        $body = (@{ error_rate = $Value } | ConvertTo-Json -Compress)
        Invoke-RestMethod -Method Post -Uri "$base/_admin/fault" `
            -ContentType "application/json" -Body $body | Out-Null
        Write-Host "[fault] service_$Service -> error_rate=$Value"
    }
    "reset" {
        Invoke-RestMethod -Method Post -Uri "$base/_admin/fault/reset" | Out-Null
        Write-Host "[fault] service_$Service -> fault reset"
    }
    "metrics-reset" {
        Invoke-RestMethod -Method Post -Uri "$base/_admin/metrics/reset" | Out-Null
        Write-Host "[fault] service_$Service -> metrics counters reset"
    }
}
