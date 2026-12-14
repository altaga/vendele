# Carga las credenciales de demo-prod/.env en los dos lugares que las usan:
#   1. AWS Secrets Manager: el backend marca el pedido como pagado en Shopify.
#   2. AWS Secrets Manager: la configuración de la página de la demo (CodiShopifyDemoStack).
# No imprime ningún valor. Se puede volver a ejecutar: reemplaza lo que haya.
#
# Uso:  pwsh -File sync-secrets.ps1

$ErrorActionPreference = 'Stop'

$envFile = Join-Path $PSScriptRoot '.env'
$names = 'SHOPIFY_SHOP', 'SHOPIFY_CLIENT_ID', 'SHOPIFY_CLIENT_SECRET',
         'CODI_SHOPIFY_API_BASE', 'CODI_SHOPIFY_API_KEY', 'TICKET_SECRET'

if (-not (Test-Path $envFile)) { throw "No existe $envFile" }

$values = @{}
foreach ($line in Get-Content $envFile) {
    if ($line -match '^\s*([A-Z_]+)\s*=(.*)$') {
        $values[$Matches[1]] = $Matches[2].Trim().Trim('"').Trim("'")
    }
}
$missing = $names | Where-Object { -not $values[$_] }
if ($missing) { throw "Faltan en .env: $($missing -join ', ')" }

Write-Host 'AWS: cargando las credenciales de Shopify...'
$temp = New-TemporaryFile
try {
    [ordered]@{
        shop         = $values.SHOPIFY_SHOP
        clientId     = $values.SHOPIFY_CLIENT_ID
        clientSecret = $values.SHOPIFY_CLIENT_SECRET
    } | ConvertTo-Json -Compress | Set-Content -Path $temp -NoNewline -Encoding utf8NoBOM
    aws secretsmanager put-secret-value `
        --secret-id codi-gateway-shopify-shopify-admin `
        --secret-string "file://$($temp.FullName)" `
        --profile bounties --region us-east-1 `
        --query Name --output text | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'AWS rechazó el secreto.' }
}
finally {
    Remove-Item $temp -Force
}
Write-Host 'AWS: listo.'

Write-Host 'AWS: cargando la configuración de la demo...'
$demo = New-TemporaryFile
try {
    $config = [ordered]@{}
    foreach ($name in $names) { $config[$name] = $values[$name] }
    $config | ConvertTo-Json -Compress | Set-Content -Path $demo -NoNewline -Encoding utf8NoBOM
    aws secretsmanager put-secret-value `
        --secret-id codi-gateway-shopify-demo-config `
        --secret-string "file://$($demo.FullName)" `
        --profile bounties --region us-east-1 `
        --query Name --output text | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'AWS rechazó el secreto de la demo.' }
}
finally {
    Remove-Item $demo -Force
}
Write-Host 'Todo cargado.'
