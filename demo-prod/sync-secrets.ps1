# Carga las credenciales de demo-prod/.env en los dos lugares que las usan:
#   1. AWS Secrets Manager: el backend marca el pedido como pagado en Shopify.
#   2. Vercel (producción, variables sensibles): la página de la demo.
# No imprime ningún valor. Se puede volver a ejecutar: reemplaza lo que haya.
#
# Uso:  pwsh -File sync-secrets.ps1

$ErrorActionPreference = 'Stop'

$envFile = Join-Path $PSScriptRoot '.env'
$web = Join-Path $PSScriptRoot 'web'
$names = 'SHOPIFY_SHOP', 'SHOPIFY_CLIENT_ID', 'SHOPIFY_CLIENT_SECRET',
         'CODI_SHOPIFY_API_BASE', 'CODI_SHOPIFY_API_KEY', 'TICKET_SECRET'

if (-not (Test-Path $envFile)) { throw "No existe $envFile" }
if (-not (Test-Path (Join-Path $web '.vercel/project.json'))) { throw 'La carpeta web no está enlazada a Vercel.' }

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

foreach ($name in $names) {
    # El valor entra por la entrada estándar para que no aparezca en la línea de comandos.
    $output = $values[$name] | vercel env add $name production --sensitive --force --cwd $web 2>&1
    if ($LASTEXITCODE -ne 0) {
        $safe = ($output | Out-String).Replace($values[$name], '<oculto>')
        throw "Vercel rechazó ${name}:`n$safe"
    }
    Write-Host "Vercel: $name listo."
}

Write-Host 'Todo cargado. Falta publicar la página.'
