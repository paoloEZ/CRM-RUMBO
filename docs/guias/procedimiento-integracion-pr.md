# Publicar, revisar e integrar un PR de RUMBO CRM

Este procedimiento usa PowerShell, Git, GitHub CLI y, para las pruebas que lo requieren, Docker Desktop. El responsable de la tarea prepara el candidato. El Orquestador Maestro revisa el SHA exacto y su base. Paolo autoriza el squash de ese candidato.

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
- Publica la rama y abre el PR hacia `main` cuando el encargo lo autorice. En **Qué cambia** indica el alcance. En **Revisión** indica qué corriste, dónde, qué resultado dio y qué queda pendiente. Pide al Orquestador un dictamen sobre el SHA y la base registrados.

```powershell
$repo = 'paoloEZ/CRM-RUMBO'
gh auth status
if ($LASTEXITCODE -ne 0) { throw 'Comprueba la sesión de GitHub CLI.' }
git push --set-upstream origin HEAD
if ($LASTEXITCODE -ne 0) { throw 'No se pudo publicar la rama.' }
$titulo = Read-Host 'Título del PR'
$descripcion = Read-Host 'Ruta al archivo Markdown con la descripción'
gh pr create --repo $repo --base main --head (git branch --show-current) --title $titulo --body-file $descripcion
```

## 3. Confirmar la autorización y ejecutar el squash

Ejecuta este bloque solo con el dictamen técnico favorable y la autorización expresa de Paolo. Usa los SHA completos registrados en la revisión. Si el candidato o `main` cambian, actualiza la rama propia, vuelve a probar la combinación y obtén las aprobaciones para el nuevo SHA y su base.

```powershell
$repo = 'paoloEZ/CRM-RUMBO'
$pr = [int](Read-Host 'Número del PR autorizado')
$shaAprobado = (Read-Host 'SHA completo del candidato aprobado').Trim()
$baseAprobada = (Read-Host 'SHA completo de main en la revisión').Trim()
if ($pr -le 0 -or $shaAprobado -notmatch '^[0-9a-f]{40}$' -or $baseAprobada -notmatch '^[0-9a-f]{40}$') {
    throw 'Revisa el número del PR y los SHA de la aprobación.'
}

gh auth status
if ($LASTEXITCODE -ne 0) { throw 'Comprueba la sesión de GitHub CLI.' }
git fetch origin refs/heads/main:refs/remotes/origin/main
if ($LASTEXITCODE -ne 0) { throw 'No se pudo verificar main.' }
$estadoJson = gh pr view $pr --repo $repo --json state,isDraft,headRefOid,baseRefName,baseRefOid,mergeable,mergeStateStatus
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
if ($estadoPR.mergeStateStatus -in @('BLOCKED', 'BEHIND', 'DIRTY', 'UNKNOWN')) {
    throw 'GitHub informa un bloqueo o un estado pendiente. Revisa los requisitos del PR.'
}

git fetch origin "refs/pull/${pr}/head"
if ($LASTEXITCODE -ne 0 -or (git rev-parse FETCH_HEAD) -ne $shaAprobado) {
    throw 'No se pudo verificar el candidato aprobado en el repositorio local.'
}
git merge-base --is-ancestor $baseAprobada $shaAprobado
if ($LASTEXITCODE -ne 0) { throw 'El candidato no desciende de la base revisada.' }

gh pr merge $pr --repo $repo --squash --match-head-commit $shaAprobado
if ($LASTEXITCODE -ne 0) { throw 'GitHub CLI no confirmó la solicitud de squash.' }
```

`--match-head-commit` verifica el candidato al solicitar el squash. La comprobación de `main` se hace antes del comando y se confirma con el padre del commit integrado. Si GitHub deja el PR en cola, espera a que figure como fusionado. [Manual de consulta del PR](https://cli.github.com/manual/gh_pr_view) · [Manual de squash](https://cli.github.com/manual/gh_pr_merge)

## 4. Verificar lo que quedó en main

```powershell
$resultadoJson = gh pr view $pr --repo $repo --json state,mergedAt,mergeCommit,url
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
if ((git rev-parse "${shaIntegrado}^{tree}") -ne (git rev-parse "${shaAprobado}^{tree}")) {
    throw 'El árbol integrado difiere del candidato. Informa el resultado a Paolo.'
}
git show -s --format='%H %T %P %s' $shaIntegrado
$resultado
```

Registra el PR, el SHA aprobado, el SHA integrado y la evidencia de aceptación. Coordina con quien mantiene el backlog antes de actualizar `HECHAS` y regenerar sus archivos.

## 5. Tratar los bloqueos

| Bloqueo | Acción |
|---|---|
| Cambió el candidato o la base | Prepara el candidato sobre el `main` vigente, repite la validación y pide un dictamen y una autorización para el nuevo SHA. |
| GitHub exige una revisión, un control o una cola | Completa los requisitos que indique el PR y comprueba el estado. Conserva las protecciones de la rama. |
| GitHub CLI carece de sesión o permisos | Informa qué comprobación falló. Paolo puede usar su sesión autorizada y repetir las comprobaciones. Mantén las credenciales fuera de los registros. |
| El entorno del agente deniega la operación | Detén la integración y comunica a Paolo el comando, el PR, el SHA y el motivo del rechazo, sin secretos. Paolo decide si corresponde ejecutarlo por su cuenta con su sesión autorizada. |
| GitHub muestra un estado incierto o el árbol difiere | Verifica el estado y conserva la rama. Eleva la discrepancia a Paolo antes de cualquier corrección sobre `main`. |

Ante un bloqueo, conserva el candidato y las evidencias. Evita el uso de privilegios administrativos para saltar requisitos, el push directo a `main` y los intentos de eludir restricciones del entorno.
