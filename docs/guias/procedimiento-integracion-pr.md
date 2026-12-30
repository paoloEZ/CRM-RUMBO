# Publicar, revisar e integrar un PR de RUMBO CRM

Este procedimiento usa PowerShell, Git, GitHub CLI y, para las pruebas que lo requieren, Docker Desktop. Paolo autoriza por separado la publicación y el squash. El Orquestador Maestro revisa el SHA, la base y el árbol esperado de la integración.

## 1. Preparar la rama

Desde un checkout válido del repositorio, identifica los worktrees y actualiza la referencia de `main`. Crea una rama propia para la tarea.

```powershell
git status --short --branch
git worktree list
git fetch origin refs/heads/main:refs/remotes/origin/main
if ($LASTEXITCODE -ne 0) { throw 'No se pudo actualizar origin/main.' }
$rama = Read-Host 'Nombre de la rama'
$rutaWorktree = Read-Host 'Ruta del nuevo worktree'
git worktree add -b $rama $rutaWorktree origin/main
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el worktree.' }
Set-Location -LiteralPath $rutaWorktree
git rev-parse HEAD
```

Para pruebas en Docker, usa un nombre de proyecto, archivo de entorno, puertos y volúmenes propios. Conserva los worktrees, contenedores y datos de los demás ingenieros. Usa los pasos de la guía de aceptación de la tarea. [Ejemplo de Docker aislado](aceptacion-t34-docker.md)

## 2. Validar y publicar

- Ejecuta las pruebas que cubren el cambio. En el backend usa pytest y Ruff sobre los archivos Python tocados. En el frontend usa `npm run tipos` y `npm run build`. En un PR documental, comprueba enlaces, regeneración de archivos derivados y alcance del diff según corresponda.
- Revisa `git diff --check` antes de crear el commit. Después comprueba el conjunto completo con `git diff --check origin/main...HEAD` y `git diff --stat origin/main...HEAD`. Registra los SHA de `HEAD` y `origin/main`, los resultados efectivos y los comandos de aceptación para Windows.
- Antes del push, obtén la autorización expresa de Paolo para el SHA completo, el repositorio público `paoloEZ/CRM-RUMBO` y la rama remota de destino. La autorización de squash corresponde a la integración de un PR ya publicado.
- Tras actualizar `origin/main`, inspecciona localmente el diff del SHA que vas a publicar, incluidos los nuevos archivos. Comprueba que esté libre de datos personales, nombres institucionales, archivos de datos reales y secretos antes de confirmar la revisión en el bloque.

```powershell
$repo = 'paoloEZ/CRM-RUMBO'
$repoAutorizado = (Read-Host 'Repositorio público autorizado por Paolo').Trim()
$ramaAutorizada = (Read-Host 'Rama remota autorizada por Paolo').Trim()
$shaPublicacion = (Read-Host 'SHA completo autorizado por Paolo para publicar').Trim()
if ($repoAutorizado -ne $repo -or $shaPublicacion -notmatch '^[0-9a-f]{40}$') {
    throw 'La autorización debe identificar el repositorio y el SHA completo.'
}
if (-not $ramaAutorizada -or $ramaAutorizada -eq 'main' -or (git branch --show-current) -cne $ramaAutorizada) {
    throw 'La rama actual debe coincidir con la rama de destino autorizada.'
}
if ((git rev-parse HEAD) -ne $shaPublicacion) {
    throw 'El SHA de HEAD difiere del autorizado para publicar.'
}
$urlsPush = @(git remote get-url --push --all origin)
$patronRepo = '^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)paoloEZ/CRM-RUMBO(\.git)?$'
if ($LASTEXITCODE -ne 0 -or $urlsPush.Count -ne 1 -or $urlsPush[0] -notmatch $patronRepo) {
    throw 'El destino efectivo de push de origin no coincide con el repositorio autorizado.'
}

git fetch origin refs/heads/main:refs/remotes/origin/main
if ($LASTEXITCODE -ne 0) { throw 'No se pudo actualizar origin/main.' }
git diff --check "origin/main...${shaPublicacion}"
if ($LASTEXITCODE -ne 0) { throw 'Revisa el diff antes de publicar.' }
git diff --stat "origin/main...${shaPublicacion}"
if ($LASTEXITCODE -ne 0) { throw 'No se pudo identificar el alcance del diff.' }
$revisionDiff = Read-Host 'Escribe SI si ya revisaste este diff y está libre de datos reales y secretos'
if ($revisionDiff -ne 'SI') { throw 'Completa la revisión del diff antes del push.' }

gh auth status
if ($LASTEXITCODE -ne 0) { throw 'Comprueba la sesión de GitHub CLI.' }
git push origin "${shaPublicacion}:refs/heads/${ramaAutorizada}"
if ($LASTEXITCODE -ne 0) { throw 'No se pudo publicar la rama.' }
```

Inspecciona el contenido con `git diff "origin/main...${shaPublicacion}"` desde una consola local. Si la rama ya tiene un PR, actualiza su descripción. Para un PR nuevo, usa `gh pr create --repo $repo --base main --head $ramaAutorizada --title $titulo --body-file $descripcion`, con el título y la ruta al Markdown del PR. En **Qué cambia** indica el alcance. En **Revisión** registra el candidato, la base, el árbol esperado, las pruebas y los pendientes. [Manual de git remote](https://git-scm.com/docs/git-remote)

## 3. Confirmar la autorización y ejecutar el squash

### 3.1. Obtener y probar el árbol esperado

| Base del candidato | Árbol que se registra para revisión |
|---|---|
| El SHA revisado desciende del `main` aprobado | El árbol del propio candidato, probado con la aceptación de la tarea. |
| La rama partió de un `main` anterior | El árbol de combinar la base vigente con el SHA del PR. Conserva ese SHA y prueba la combinación en otro worktree. |

Para una rama anterior, prepara la combinación en un worktree nuevo, con un proyecto Docker propio. Compara el árbol calculado con el índice del worktree antes de probar. Si hay un conflicto, conserva el worktree para diagnosticarlo y somete a revisión un candidato que lo resuelva.

```powershell
$basePrueba = (Read-Host 'SHA completo de main que se va a probar').Trim()
$shaPrueba = (Read-Host 'SHA completo del candidato del PR').Trim()
$rutaPrueba = Read-Host 'Ruta de un nuevo worktree para probar la combinación'
$arbolCombinado = git merge-tree --write-tree --no-messages $basePrueba $shaPrueba
if ($LASTEXITCODE -ne 0 -or $arbolCombinado -notmatch '^[0-9a-f]{40}$') {
    throw 'Git no pudo calcular una combinación limpia.'
}
git worktree add --detach $rutaPrueba $basePrueba
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el worktree de prueba.' }
git -C $rutaPrueba merge --no-commit --no-ff $shaPrueba
if ($LASTEXITCODE -ne 0) { throw 'No se pudo preparar una combinación limpia en el worktree.' }
$arbolWorktree = git -C $rutaPrueba write-tree
if ($LASTEXITCODE -ne 0 -or $arbolWorktree -ne $arbolCombinado) {
    throw 'El árbol del worktree difiere del calculado por Git.'
}
$arbolWorktree
```

Ejecuta la aceptación en ese worktree. Al terminar, comprueba que `git -C $rutaPrueba diff --exit-code` siga limpio respecto del índice y que `git -C $rutaPrueba write-tree` devuelva el árbol probado. Registra el SHA del candidato, la base, el árbol y los resultados. Si está disponible `refs/pull/<número>/merge`, coteja también sus padres y su árbol con los mismos valores mediante la comprobación del apartado siguiente. Este fue el enfoque de T-19. [Manual de git merge-tree](https://git-scm.com/docs/git-merge-tree) · [Validación de T-19](aceptacion-t19-docker.md) · [Commit de prueba de GitHub](https://docs.github.com/en/rest/pulls/pulls#get-a-pull-request)

### 3.2. Comprobar el dictamen y ejecutar el squash

Usa este bloque solo con el dictamen técnico favorable y la autorización expresa de Paolo para el candidato, su base y el árbol esperado. Si cambia el SHA o avanza `main`, prueba la nueva combinación y renueva ambas aprobaciones. Respeta cualquier requisito de GitHub que obligue a actualizar la rama.

```powershell
$repo = 'paoloEZ/CRM-RUMBO'
$pr = [int](Read-Host 'Número del PR autorizado')
$shaAprobado = (Read-Host 'SHA completo del candidato aprobado').Trim()
$baseAprobada = (Read-Host 'SHA completo de main en la revisión').Trim()
$arbolAprobado = (Read-Host 'SHA completo del árbol probado y aprobado').Trim()
$shaInvalidos = @(@($shaAprobado, $baseAprobada, $arbolAprobado) -notmatch '^[0-9a-f]{40}$')
if ($pr -le 0 -or $shaInvalidos.Count -gt 0) {
    throw 'Revisa el número del PR y los SHA del candidato, la base y el árbol.'
}

gh auth status
if ($LASTEXITCODE -ne 0) { throw 'Comprueba la sesión de GitHub CLI.' }
git fetch origin refs/heads/main:refs/remotes/origin/main
if ($LASTEXITCODE -ne 0) { throw 'No se pudo verificar main.' }
$estadoJson = gh pr view $pr --repo $repo --json 'state,isDraft,headRefOid,baseRefName,baseRefOid,mergeable,mergeStateStatus'
if ($LASTEXITCODE -ne 0) { throw 'No se pudo consultar el PR.' }
$estadoPR = $estadoJson | ConvertFrom-Json
$estadoPR

if ($estadoPR.state -ne 'OPEN' -or $estadoPR.isDraft -or $estadoPR.baseRefName -ne 'main') {
    throw 'El PR debe estar abierto, listo para revisión y dirigido a main.'
}
if ($estadoPR.headRefOid -ne $shaAprobado) { throw 'Cambió el SHA del candidato.' }
if ($estadoPR.baseRefOid -ne $baseAprobada -or (git rev-parse origin/main) -ne $baseAprobada) {
    throw 'Cambió main. Actualiza, valida y solicita una nueva aprobación.'
}
if ($estadoPR.mergeable -ne 'MERGEABLE') { throw 'GitHub todavía no confirma que el PR sea fusionable.' }
if ($estadoPR.mergeStateStatus -in @('BLOCKED', 'DIRTY', 'UNKNOWN')) {
    throw 'GitHub informa un bloqueo o un estado pendiente. Revisa los requisitos del PR.'
}

git fetch origin "refs/pull/${pr}/head"
if ($LASTEXITCODE -ne 0 -or (git rev-parse FETCH_HEAD) -ne $shaAprobado) {
    throw 'No se pudo verificar el candidato aprobado en el repositorio local.'
}
git merge-base --is-ancestor $baseAprobada $shaAprobado
switch ($LASTEXITCODE) {
    0 { $arbolEsperado = git rev-parse "${shaAprobado}^{tree}" }
    1 { $arbolEsperado = git merge-tree --write-tree --no-messages $baseAprobada $shaAprobado }
    default { throw 'No se pudo comprobar la relación entre el candidato y la base.' }
}
if ($LASTEXITCODE -ne 0 -or $arbolEsperado -ne $arbolAprobado) {
    throw 'El árbol calculado difiere del árbol probado y aprobado.'
}

$refCombinada = "refs/pull/${pr}/merge"
git ls-remote --exit-code origin $refCombinada | Out-Null
$estadoRef = $LASTEXITCODE
if ($estadoRef -eq 0) {
    git fetch origin $refCombinada
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo traer la combinación publicada por GitHub.' }
    $padresGitHub = git show -s --format=%P FETCH_HEAD
    if ($LASTEXITCODE -ne 0 -or $padresGitHub -ne "$baseAprobada $shaAprobado") {
        throw 'La combinación de GitHub no corresponde a la base y al candidato aprobados.'
    }
    $arbolGitHub = git rev-parse 'FETCH_HEAD^{tree}'
    if ($LASTEXITCODE -ne 0 -or $arbolGitHub -ne $arbolAprobado) {
        throw 'El árbol de GitHub difiere del árbol probado y aprobado.'
    }
} elseif ($estadoRef -ne 2) {
    throw 'No se pudo comprobar la disponibilidad de la combinación en GitHub.'
}

git fetch origin refs/heads/main:refs/remotes/origin/main
if ($LASTEXITCODE -ne 0 -or (git rev-parse origin/main) -ne $baseAprobada) {
    throw 'No se pudo confirmar la base aprobada antes del squash.'
}

gh pr merge $pr --repo $repo --squash --match-head-commit $shaAprobado
if ($LASTEXITCODE -ne 0) { throw 'GitHub CLI no confirmó la solicitud de squash.' }
```

`--match-head-commit` verifica el candidato al solicitar el squash. La comprobación de `main` se hace antes del comando y se confirma con el padre del commit integrado. Si GitHub deja el PR en cola, espera a que figure como fusionado. [Manual de consulta del PR](https://cli.github.com/manual/gh_pr_view) · [Manual de squash](https://cli.github.com/manual/gh_pr_merge)

## 4. Verificar lo que quedó en main

```powershell
$resultadoJson = gh pr view $pr --repo $repo --json 'state,mergedAt,mergeCommit,url'
if ($LASTEXITCODE -ne 0) { throw 'No se pudo consultar el resultado del PR.' }
$resultado = $resultadoJson | ConvertFrom-Json
if ($resultado.state -ne 'MERGED' -or -not $resultado.mergeCommit.oid) {
    throw 'El PR todavía no figura como fusionado.'
}
$shaIntegrado = $resultado.mergeCommit.oid
git fetch origin refs/heads/main:refs/remotes/origin/main
if ($LASTEXITCODE -ne 0) { throw 'No se pudo actualizar origin/main.' }
git merge-base --is-ancestor $shaIntegrado origin/main
if ($LASTEXITCODE -ne 0) { throw 'El commit informado por GitHub no aparece en origin/main.' }
if ((git show -s --format=%P $shaIntegrado) -ne $baseAprobada) {
    throw 'El padre del squash difiere de la base revisada. Informa el resultado a Paolo.'
}
$arbolIntegrado = git rev-parse "${shaIntegrado}^{tree}"
if ($LASTEXITCODE -ne 0 -or $arbolIntegrado -ne $arbolAprobado) {
    throw 'El árbol integrado difiere del árbol probado y aprobado. Informa el resultado a Paolo.'
}
git show -s --format='%H %T %P %s' $shaIntegrado
$resultado
```

Registra el PR, el candidato, la base, el árbol aprobado, el SHA integrado y la evidencia de aceptación. Coordina con quien mantiene el backlog antes de actualizar `HECHAS` y regenerar sus archivos.

## 5. Tratar los bloqueos

| Bloqueo | Acción |
|---|---|
| Cambió el candidato o la base | Valida el nuevo árbol con la base vigente y pide un dictamen y una autorización para esa combinación. |
| GitHub exige una revisión, un control o una cola | Completa los requisitos que indique el PR y comprueba el estado. Conserva las protecciones de la rama. |
| GitHub CLI carece de sesión o permisos | Informa qué comprobación falló. Paolo puede usar su sesión autorizada y repetir las comprobaciones. Mantén las credenciales fuera de los registros. |
| El entorno del agente deniega la operación | Detén la integración y comunica a Paolo el comando, el PR, el SHA y el motivo del rechazo, sin secretos. Paolo decide si corresponde ejecutarlo por su cuenta con su sesión autorizada. |
| GitHub muestra un estado incierto o el árbol difiere | Verifica el estado y conserva la rama. Eleva la discrepancia a Paolo antes de cualquier corrección sobre `main`. |

Ante un bloqueo, conserva el candidato y las evidencias. Evita el uso de privilegios administrativos para saltar requisitos, el push directo a `main` y los intentos de eludir restricciones del entorno.
