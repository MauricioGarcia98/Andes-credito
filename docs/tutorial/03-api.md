# 03 · La API de la empresa

## Qué vas a construir

Una API en **FastAPI** que imita a los sistemas externos, con sus mañas reales:

| Endpoint | Imita a | Detalle realista |
|---|---|---|
| `POST /oauth/token` | servidor OAuth2 | client-credentials, tokens que vencen |
| `GET /cobranzas/v1/gestiones` | sistema del call center | paginación por cursor, `X-Total-Count`, rate limit (429) |
| `GET /buro/v1/informes/{dni}` | buró de crédito | API key, cobra por consulta, timeouts |
| `POST /webhooks/pagos` | receptor de webhooks del procesador | firma HMAC, publica en **Event Hubs** |
| `PUT /admin/chaos` | (interno) | activa incidentes: paginación nueva, timeouts, montos en double |

En Azure corre en **Container Apps**; en local con `make api` (uvicorn).

## Decisiones técnicas

| Decisión | Opciones | Elegido | Por qué |
|---|---|---|---|
| Framework | Flask, Django, FastAPI | **FastAPI** | tipado, validación automática, OpenAPI/Swagger gratis, async para el webhook |
| Paginación | `page=N`, offset, cursor | **cursor `(updated_at, action_id)`** | estable aunque se inserten filas mientras paginás (con offset te salteás o repetís filas) |
| Autenticación de webhooks | IP allowlist, token fijo | **HMAC-SHA256 del body** | prueba que el body no se alteró y que lo mandó quien tiene el secreto; `compare_digest` evita ataques de tiempo |
| Cola de eventos | escribir directo a archivos, Kafka propio | **Azure Event Hubs** (protocolo Kafka) | administrado, Databricks lo lee como Kafka, desacopla al receptor del lakehouse |
| Dónde corre | App Service, AKS, Container Apps | **Container Apps** | cobra por uso, HTTPS incluido; App Service tenía cuota 0 en la suscripción nueva |

## El código importante

**Paginación por cursor** ([`source_apis/app/main.py`](../../source_apis/app/main.py)):

```python
@app.get("/cobranzas/v1/gestiones")
def gestiones(response: Response, updated_since: datetime | None = None, cursor: str | None = None, ...):
    cur.execute("SELECT count(*) AS n FROM cobranzas.actions WHERE updated_at > %s", (since,))
    response.headers["X-Total-Count"] = str(total)          # para que el cliente valide completitud
    if cursor:
        c_ts, c_id = _decode_cursor(cursor)
        cur.execute("... WHERE a.updated_at > %s AND (a.updated_at, a.action_id) > (%s, %s) "
                    "ORDER BY a.updated_at, a.action_id LIMIT %s", (since, c_ts, c_id, limit))
    next_cursor = _encode_cursor(rows[-1]["updated_at"], rows[-1]["action_id"]) if len(rows) == limit else None
    return {"data": rows, "next_cursor": next_cursor}
```

La comparación de tuplas `(updated_at, action_id) > (ts, id)` es la clave: ordena de forma **total** (dos filas
con el mismo `updated_at` se desempatan por id), así ninguna fila se pierde entre páginas.

**Webhook firmado → Event Hubs**:

```python
@app.post("/webhooks/pagos", status_code=202)
async def webhook_pagos(request: Request, x_andes_signature: str = Header(default="")) -> dict:
    body = await request.body()
    expected = hmac.new(SETTINGS.webhook_secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, x_andes_signature):
        raise HTTPException(401, "firma inválida")
    event = json.loads(body)
    event["received_at"] = datetime.now(UTC).isoformat()
    await run_in_threadpool(state["publisher"].publish, event)   # Event Hubs (o archivo en local)
    return {"status": "accepted", "event_id": event["event_id"]}
```

Responde **202 Accepted** (no 200): "lo recibí, lo proceso después". El receptor no transforma nada: solo valida
y encola. Si el lakehouse está caído, los eventos esperan en Event Hubs (retención de 1 día).

## El modo caos (incidentes provocados)

[`source_apis/app/chaos.py`](../../source_apis/app/chaos.py) guarda en Postgres qué incidentes están activos.
Los scripts de [`generators/chaos/`](../../generators/chaos/) los activan para practicar:

| Script | Qué rompe | Qué tiene que pasar |
|---|---|---|
| `bonus_api_paginacion` | la API pasa a `page=N` sin `next_cursor` | el extractor detecta que leyó menos que `X-Total-Count` y falla |
| `bonus_rate_limit_token` | 429 y tokens que vencen rápido | backoff con `Retry-After` y renovación del token |
| `inc04_buro_timeouts` | el buró tarda y corta | sin reintentos automáticos; el control de costo avisa |
| `inc03_montos_double` | los montos llegan como `double` | la conciliación detecta centavos de diferencia |

## Cómo probarlo

```bash
make api                                   # http://localhost:8000/docs (Swagger)
curl -s localhost:8000/health
python -m generators.chaos.bonus_api_paginacion   # activar un incidente
```

## Qué tenés que ver

![API](../capturas/05-api.png)
![Swagger](../capturas/05b-api-swagger.png)
![Caos: paginación](../capturas/06-chaos-paginacion.png)
![Rate limit](../capturas/09-rate-limit.png)

En Azure, la misma imagen corre en Container Apps:

![Container App](../capturas/azure/53-portal-container-app.png)

## Errores típicos

| Error | Causa | Solución |
|---|---|---|
| App Service: cuota 0 (incluso el plan gratis) | suscripción nueva | Container Apps (otra cuota) |
| Event Hubs rechazaba la conexión Kafka | el plan Basic no soporta Kafka | plan **Standard** |
| Webhooks 401 | se firmaba un JSON distinto al enviado (orden de claves) | firmar exactamente los bytes que se envían (`sort_keys=True`) |

## Para entrevistas

> "La API imita sistemas externos con sus defectos reales: paginación por cursor que un día cambia, 429, tokens
> que vencen, webhooks firmados con HMAC. El receptor solo valida y encola en Event Hubs: desacopla la recepción
> del procesamiento y nunca pierde un pago aunque el lakehouse esté caído."
