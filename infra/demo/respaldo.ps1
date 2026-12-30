# Respalda el CRM de la demo y restaura el archivo en un proyecto distinto.
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('Crear', 'Restaurar')]
    [string] $Accion,

    [Parameter(Mandatory)]
    [ValidatePattern('^rumbo-demo-[a-z0-9][a-z0-9-]*$')]
    [string] $Proyecto,

    [Parameter(Mandatory)]
    [string] $Entorno,

    [Parameter(Mandatory)]
    [string] $Archivo,

    [ValidateSet('crm', 'crm_respaldo')]
    [string] $BaseOrigen = 'crm',

    [ValidatePattern('^[a-fA-F0-9]{64}$')]
    [string] $Sha256
)

$ErrorActionPreference = 'Stop'
$raiz = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$entornoResuelto = (Resolve-Path -LiteralPath $Entorno).Path
$ruta = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Archivo)
if ([IO.Path]::GetExtension($ruta) -ne '.dump') {
    throw 'Usa un archivo con extensión .dump.'
}
$opciones = @(
    'compose', '--project-directory', $raiz, '--env-file', $entornoResuelto, '-p', $Proyecto,
    '-f', (Join-Path $raiz 'compose.yaml'), '-f', (Join-Path $raiz 'compose.demo.yaml')
)

function Ejecutar-Compose([string[]] $Argumentos) {
    & docker @opciones @Argumentos
    if ($LASTEXITCODE -ne 0) {
        throw "Docker Compose devolvió el código $LASTEXITCODE al ejecutar $($Argumentos[0])."
    }
}

$contenedor = Ejecutar-Compose @('ps', '--status', 'running', '-q', 'db')
if (-not $contenedor) {
    throw 'Arranca primero la base del proyecto Docker de la demo.'
}
$etiqueta = docker inspect --format '{{ index .Config.Labels "rumbo.demo" }}' $contenedor
if ($LASTEXITCODE -ne 0 -or $etiqueta -ne 'true') {
    throw 'La base debe pertenecer a un proyecto iniciado con compose.demo.yaml.'
}

function Consultar-Base([string] $Base, [string] $Sql) {
    Ejecutar-Compose @(
        'exec', '-T', 'db', 'psql', '-X', '--username=postgres', "--dbname=$Base",
        '--no-align', '--tuples-only', '--set=ON_ERROR_STOP=1', '--command', $Sql
    )
}

$identificador = [guid]::NewGuid().ToString('N')
$temporal = "/tmp/rumbo-$identificador.dump"
if ($Accion -eq 'Crear') {
    if (Test-Path -LiteralPath $ruta) {
        throw 'El archivo de respaldo ya existe. Elige un nombre nuevo.'
    }
    $version = Consultar-Base $BaseOrigen 'SELECT version_num FROM crm.alembic_version'
    if (-not $version) {
        throw 'La base de origen debe tener las migraciones aplicadas.'
    }
    $parcial = Join-Path ([IO.Path]::GetDirectoryName($ruta)) "rumbo-$identificador.parcial.dump"
    try {
        Ejecutar-Compose @(
            'exec', '-T', 'db', 'pg_dump', '--username=postgres', "--dbname=$BaseOrigen",
            '--format=custom', "--file=$temporal"
        )
        Ejecutar-Compose @('exec', '-T', 'db', 'pg_restore', '--list', $temporal) | Out-Null
        Ejecutar-Compose @('cp', "db:$temporal", $parcial)
        [IO.File]::Move($parcial, $ruta)
    } finally {
        if (Test-Path -LiteralPath $parcial) { Remove-Item -LiteralPath $parcial }
        & docker @opciones exec -T db rm -f -- $temporal | Out-Null
    }
} else {
    $huella = (Get-FileHash -LiteralPath $ruta -Algorithm SHA256).Hash
    if ($Sha256 -and $Sha256 -ne $huella) {
        throw 'La huella del respaldo difiere de la esperada.'
    }
    $esNueva = Consultar-Base 'crm' "SELECT to_regclass('crm.alembic_version') IS NULL"
    if ($esNueva -ne 't') {
        throw 'Restaura en otro proyecto. Su base crm debe estar recién inicializada.'
    }
    try {
        Ejecutar-Compose @('cp', $ruta, "db:$temporal")
        Ejecutar-Compose @('exec', '-T', 'db', 'pg_restore', '--list', $temporal) | Out-Null
        Ejecutar-Compose @(
            'exec', '-T', 'db', 'createdb', '--username=postgres', '--template=template0', 'crm_respaldo'
        )
        $permisos = @'
REVOKE ALL ON DATABASE crm_respaldo FROM PUBLIC;
GRANT CONNECT ON DATABASE crm_respaldo TO crm_migraciones, crm_app, crm_automatizacion, metabase_lector;
GRANT CREATE ON DATABASE crm_respaldo TO crm_migraciones;
'@
        Consultar-Base 'crm_respaldo' $permisos | Out-Null
        Ejecutar-Compose @(
            'exec', '-T', 'db', 'pg_restore', '--username=postgres', '--dbname=crm_respaldo',
            '--single-transaction', '--exit-on-error', $temporal
        )
    } finally {
        & docker @opciones exec -T db rm -f -- $temporal | Out-Null
    }
    $version = Consultar-Base 'crm_respaldo' 'SELECT version_num FROM crm.alembic_version'
    if (-not $version) {
        throw 'No se encontró la versión de Alembic en la base restaurada.'
    }
}

[pscustomobject]@{
    Accion = $Accion
    Archivo = $ruta
    Alembic = $version
    SHA256 = (Get-FileHash -LiteralPath $ruta -Algorithm SHA256).Hash
}
