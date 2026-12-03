# api-perf-demo

Detecta regresiones de rendimiento en cada pull request, antes de que lleguen a producción.

Cada vez que se abre un PR, este proyecto levanta la API con el código de `main` y con el código del PR en el mismo runner, les aplica la misma carga con Gatling, compara el p95 y comenta el resultado en el PR.

## El problema

Un cambio que parece inocente puede volver lenta una API sin que ningún test funcional falle. Los umbrales fijos ("el p95 debe ser menor a 800 ms") no lo detectan: en esta demo, un N+1 multiplicó la latencia por 8 y aun así seguía muy por debajo de ese límite.

La solución es comparar de forma relativa contra `main`, en la misma máquina y al mismo tiempo, para que el ruido del runner afecte a ambas versiones por igual.

## Resultado de la demo

| Caso | main (p95) | PR (p95) | Diferencia | Resultado |
|---|---|---|---|---|
| PR #1: refactor de `list_users` con un N+1 | 6 ms | 48 ms | +700% | Regresión detectada, check en rojo |
| PR #2: cambio sin efecto en el rendimiento (README) | 6 ms | 6 ms | +0% | OK, check en verde |

Valores del p95 de `Listar usuarios`, como mediana de 3 corridas alternadas en GitHub Actions.

<!-- Agrega aquí las capturas:
![PR con regresión](docs/pr-regresion.png)
![PR sin regresión](docs/pr-ok.png)
-->

## Cómo funciona

1. El workflow `.github/workflows/perf.yml` se dispara en cada PR hacia `main`.
2. Hace checkout de `main` y del resultado del PR en carpetas separadas.
3. Levanta las dos APIs en puertos distintos, cada una con una base SQLite nueva y 300 usuarios sembrados.
4. Ejecuta la simulación de Gatling en 3 rondas alternadas: main, PR, main, PR, main, PR.
5. `performance/compare.py` toma el p95 de cada corrida, calcula la mediana por versión y compara.
6. Publica una tabla como comentario en el PR y hace fallar el check si hay regresión.

La decisión de pasa o falla es determinista (umbral y estadística), sin IA.

Se marca regresión cuando el p95 del PR supera al de `main` en más de 50% y en más de 10 ms. Se exigen ambas condiciones para evitar falsas alarmas con endpoints muy rápidos.

## Estructura

```
main.py                      API de ejemplo (FastAPI + SQLite)
performance/
  pom.xml                    Proyecto Maven de Gatling
  compare.py                 Compara los resultados y genera el reporte
  src/test/java/
    ApiPerformance.java      Simulación: login + GET /users
.github/workflows/perf.yml   Workflow del PR
.env.example                 Variables de entorno necesarias
```

## Probarlo en local

Requisitos: Python 3.11 o superior, Java 17 o superior y Maven.

```bash
# 1. API
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
set -a; source .env; set +a
uvicorn main:app --port 8000
```

En otra terminal, con las mismas variables cargadas:

```bash
# 2. Sembrar datos
for i in $(seq 1 200); do curl -s -o /dev/null -X POST "http://127.0.0.1:8000/create-user/seed$i"; done

# 3. Correr la carga
cd performance
API_USER="$ADMIN_USER" API_PASS="$ADMIN_PASS" mvn gatling:test -Dgatling.simulationClass=ApiPerformance
```

El reporte HTML queda en `performance/target/gatling/`.

## Configuración

Variables de la simulación (`ApiPerformance`):

| Variable | Valor por defecto | Descripción |
|---|---|---|
| `BASE_URL` | `http://127.0.0.1:8000` | URL de la API |
| `API_USER` / `API_PASS` | `admin` / `cambia_esto` | Credenciales del login |
| `USERS_PER_SEC` | `5` | Usuarios nuevos por segundo |
| `DURATION_SEC` | `30` | Duración de la fase constante |
| `MAX_P95_MS` | `800` | Límite absoluto del p95 (en el CI se desactiva) |

Variables del comparador (`compare.py`):

| Variable | Valor por defecto | Descripción |
|---|---|---|
| `REQUEST_NAME` | `Listar usuarios` | Petición de Gatling a comparar |
| `THRESHOLD_PCT` | `50` | Aumento relativo mínimo para marcar regresión |
| `MIN_DIFF_MS` | `10` | Diferencia absoluta mínima en ms |

## Usarlo en tu proyecto

Por ahora se adapta copiando archivos:

1. Copia `performance/` y `.github/workflows/perf.yml` a tu repositorio.
2. Cambia en `ApiPerformance.java` el login y los endpoints por los de tu API.
3. Ajusta en el workflow cómo se instala y arranca tu aplicación, y cómo se siembran los datos.
4. Calibra `THRESHOLD_PCT` y `MIN_DIFF_MS` según la latencia normal de tu API.

## Limitaciones

- El ruido de los runners compartidos de GitHub existe. Por eso se comparan versiones en el mismo runner y se usa la mediana de varias corridas, pero un cambio pequeño puede no detectarse.
- Con endpoints muy rápidos, la diferencia absoluta mínima de 10 ms deja pasar regresiones moderadas. Calíbralo para tu caso.
- Mide un solo escenario y un solo endpoint. Una API real necesita simulaciones que cubran sus flujos críticos.
- El ejemplo está pensado para APIs que se pueden levantar dentro del runner, con una base de datos desechable.
- La API de ejemplo es de juguete: sus credenciales y su token son solo para pruebas. No uses esto como plantilla de seguridad.

## Próximos pasos

- GitHub Action reutilizable, para usarla sin copiar scripts.
- Explicación con IA de la causa probable en el comentario del PR (la decisión de pasa o falla seguirá siendo determinista).
- Soporte para k6.

## Licencia

Pendiente de definir.
