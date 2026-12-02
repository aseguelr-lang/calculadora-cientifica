# Calculadora Científica · FastAPI

Webapp simple de calculadora científica: API REST en **Python + FastAPI**, servida con **Uvicorn**, con una interfaz web (HTML/CSS/JS sin dependencias) y lista para **Docker**.

## Estructura

```
calculadora/
├── app/
│   ├── main.py          # App FastAPI: endpoints + archivos estáticos
│   ├── evaluator.py     # Evaluador seguro de expresiones (AST, sin eval)
│   ├── schemas.py       # Modelos Pydantic de entrada/salida
│   └── static/          # Interfaz web
│       ├── index.html
│       ├── styles.css
│       └── app.js
├── tests/               # Pruebas con pytest
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── requirements-dev.txt
```

## Ejecutar

### Con Docker

```bash
docker build -t calculadora-cientifica .
docker run -p 8000:8000 calculadora-cientifica
```

o bien `docker compose up --build`.

### En local

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Abre <http://localhost:8000> para la calculadora y <http://localhost:8000/docs> para la documentación interactiva de la API (Swagger).

### Pruebas

```bash
pytest -q
```

## API

| Método | Ruta              | Descripción                                  |
|--------|-------------------|----------------------------------------------|
| GET    | `/api/health`     | Estado del servicio                          |
| POST   | `/api/calculate`  | Evalúa una expresión                         |
| GET    | `/api/history`    | Últimos cálculos (`?limit=20`)               |
| DELETE | `/api/history`    | Borra el historial                           |
| GET    | `/api/functions`  | Catálogo de funciones y constantes           |

**Ejemplo**

```bash
curl -X POST http://localhost:8000/api/calculate \
  -H "Content-Type: application/json" \
  -d '{"expression": "2sin(30) + √16", "angle_mode": "deg"}'
```

```json
{ "expression": "2sin(30) + √16", "result": 5.0, "formatted": "5", "angle_mode": "deg" }
```

Campos de la petición: `expression` (obligatorio), `angle_mode` (`deg` | `rad`, por defecto `deg`), `ans` (resultado anterior, usable como `ans`) y `save` (guardar en historial, por defecto `true`). Los errores de cálculo devuelven **400** con `{"detail": "mensaje"}`; los de validación, **422**.

## Qué admite

- Operadores: `+ − × ÷ ^ mod`, paréntesis y multiplicación implícita (`2π`, `3(4+1)`, `2sin(30)`)
- Trigonometría en grados o radianes: `sin cos tan asin acos atan`, hiperbólicas `sinh cosh tanh …`
- Logaritmos: `ln`, `log` (base 10), `log(x, b)`, `log2`, `exp`
- Raíces y potencias: `√x`, `sqrt`, `cbrt`, `root(x, n)`, `x^y`
- Otras: `x!`, `abs`, `floor`, `ceil`, `round(x, n)`, `nCr`, `nPr`
- Constantes: `π`/`pi`, `e`, `tau`, `phi`, y `ans`

## Seguridad

La expresión **nunca** se pasa a `eval`. Se convierte en un árbol AST y solo se evalúan nodos permitidos (números, operadores aritméticos, funciones de una lista blanca y constantes). Además se limitan la longitud (500 caracteres), la complejidad del árbol, el tamaño de los exponentes y del factorial, para evitar abusos que bloqueen el servidor.

## Configuración

| Variable        | Por defecto | Uso                                      |
|-----------------|-------------|------------------------------------------|
| `PORT`          | `8000`      | Puerto de Uvicorn dentro del contenedor  |
| `HISTORY_LIMIT` | `50`        | Cálculos guardados en el historial       |
| `CORS_ORIGINS`  | `*`         | Orígenes permitidos, separados por comas |

El historial vive en memoria: se borra al reiniciar y no se comparte entre varias réplicas. Para producción con varias instancias conviene moverlo a Redis o a una base de datos.
