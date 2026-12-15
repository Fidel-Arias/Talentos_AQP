# Guía de contribución — Talentos AQP

Equipo de 4 desarrolladores. Todo cambio entra por **Pull Request** con al menos **1 aprobación** de otro integrante.

## Ramas

| Rama | Uso | Recibe cambios de |
|---|---|---|
| `main` | Producción | PR desde `develop` (o `hotfix/*`) |
| `develop` | Desarrollo / integración | PR desde `feature/*`, `fix/*`, `docs/*` |
| `feature/<fase>-<tarea>` | Nueva funcionalidad | Sale de `develop` |
| `fix/<desc>` | Corrección no urgente | Sale de `develop` |
| `hotfix/<desc>` | Corrección urgente en producción | Sale de `main`, vuelve a `main` y `develop` |
| `docs/<desc>` | Solo documentación | Sale de `develop` |

Ramas base por fase: `feature/esqueleto-base`, `feature/auth`, `feature/horarios`, `feature/pagos-mercadopago`. Si dos personas trabajan en la misma fase, cada una usa su propia rama (ej. `feature/auth-google`, `feature/auth-correo`).

**Nunca** hacer push directo a `main` ni a `develop`.

## Flujo de trabajo

### 1. Empezar una tarea

```bash
git checkout develop
git pull origin develop
git checkout -b feature/auth-google
```

### 2. Trabajar y hacer commits

Commits pequeños con [Conventional Commits](https://www.conventionalcommits.org/es/):

```bash
git add .
git commit -m "feat(auth): login con Google"
```

| Tipo | Cuándo |
|---|---|
| `feat` | Nueva funcionalidad |
| `fix` | Corrección de error |
| `docs` | Documentación |
| `refactor` | Cambio de código sin cambiar comportamiento |
| `test` | Tests |
| `chore` | Configuración, dependencias, CI |

Scope sugerido: `auth`, `alumnos`, `horarios`, `pagos`, `frontend`, `infra`.

### 3. Actualizar y subir la rama

Traer lo último de `develop` y resolver conflictos **en tu máquina** antes de subir:

```bash
git fetch origin
git rebase origin/develop
git push -u origin feature/auth-google
```

Si la rama ya estaba subida y hiciste rebase:

```bash
git push --force-with-lease
```

`--force-with-lease` solo en **tu propia** rama. Nunca en `main` ni `develop`.

### 4. Abrir el Pull Request

1. En GitHub, botón **Compare & pull request**.
2. Base: **`develop`** (revisa que no diga `main`).
3. Título en formato Conventional Commit: `feat(auth): login con Google`.
4. Descripción: qué cambia, cómo probarlo, capturas si hay UI.
5. Asignar al menos un compañero como revisor.

### 5. Revisión

- El revisor comenta, pide cambios o aprueba.
- Si subes nuevos commits, la aprobación se invalida y hay que volver a aprobar.
- Todas las conversaciones deben quedar resueltas.
- Merge con **Squash and merge** (un commit por PR en `develop`).

### 6. Después del merge

```bash
git checkout develop
git pull origin develop
git branch -d feature/auth-google
```

### Pasar a producción

Cuando `develop` está estable: PR de `develop` → `main`, revisión del equipo y merge.

**El merge en `main` despliega en producción**: si la CI pasa, el VPS se actualiza solo. Antes de mezclar, revisa si el cambio necesita variables nuevas en el `.env` del servidor. Después, comprueba el trabajo `desplegar` en la pestaña Actions y abre el sitio. Detalle en [docs/despliegue.md](docs/despliegue.md).

## Checklist antes de abrir un PR

- [ ] La rama está actualizada con `develop` (rebase hecho).
- [ ] Tests pasan: `pytest` (backend) y `npm test` (frontend).
- [ ] Lint sin errores: `ruff check .`, `mypy app`, `npm run lint`.
- [ ] Endpoints nuevos tienen tests.
- [ ] Cambios de BD tienen migración Alembic (sin editar migraciones ya mergeadas).
- [ ] `.env.example` actualizado si agregaste variables.
- [ ] No hay secretos, `.env`, credenciales ni datos de tarjeta en el código ni en logs.

## Seguridad

- Secretos solo en `.env` local o en el gestor de secretos del entorno. Si subes una credencial por error, avisa al equipo de inmediato y **rótala**: borrarla del repo no basta.
- En desarrollo usar siempre credenciales de **prueba** de Mercado Pago.
- Nunca guardar ni registrar en logs números de tarjeta, CVV ni tokens de pago completos.

## Uso de Claude Code

Claude Code lee `CLAUDE.md` y `docs/PLAN.md` automáticamente. Trabaja siempre en tu rama `feature/*` y sigue este mismo flujo de PR.
