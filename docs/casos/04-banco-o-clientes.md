# Caso 4 · "¿Es culpa del banco o de los clientes?"

**Quién pregunta:** Tesorería, después de ver muchos débitos rechazados · **Cuesta plata porque:** si es el banco,
se reclama y se cambia de proveedor; si son los clientes, es riesgo de crédito.

## La pregunta, como llega
> "Están rebotando muchos débitos automáticos. ¿El banco nos está fallando?"

## Por qué es ambigua
- "Rebotar" mezcla dos motivos con soluciones opuestas: **error del banco** (`ERROR_ARCHIVO_DEBITO`) vs.
  **cliente sin fondos** (`FONDOS_INSUFICIENTES`).
- La cantidad de rechazos sube aunque nada falle, porque la cartera crece: hay que mirar **tasas**, no cantidades.
- Un rechazo no es una pérdida si el cliente paga después por otro medio: hay que mirar el **recupero**.

## Resultado (`gold.caso_debitos_por_banco`, 2026)
| Banco | Intentos | Error del banco | Sin fondos |
|---|---|---|---|
| Banco Austral | 37.237 | 0,0 % | 4,87 % |
| Banco Cuyo | 17.655 | 0,0 % | 5,14 % |
| Banco Pampa | 27.758 | 0,0 % | 4,75 % |
| Banco del Plata | 29.177 | 0,0 % | 4,49 % |
| Billetera Ñandú | 25.572 | 0,0 % | 4,84 % |

Recupero dentro de 30 días de los rechazos por falta de fondos: **1,6 % a 2,6 %** (casi nunca se cobran solos).

![](img/caso4-debitos.png)

## Qué decide la empresa
- **No es el banco**: en este escenario no hay un solo error de archivo. Los rechazos son clientes sin saldo, parejos
  entre bancos → es riesgo de crédito y va a la estrategia de cobranza temprana (casi no se recuperan solos).
- Se deja una **alerta** por banco cuando la tasa de `ERROR_ARCHIVO_DEBITO` supere 1 % (en el escenario `historia`,
  Banco del Plata llega a 3,5 % y se recupera solo el 40 % de esos rechazos: ahí sí había que reclamar).

## Qué contesta Genie
| Pregunta al agente Cobranzas | Esperado |
|---|---|
| "¿Qué banco rechaza más débitos?" | Separar por motivo y mostrar **tasas** por banco, no cantidades. |
| "¿El banco nos falla?" | Responder con la tasa de `ERROR_ARCHIVO_DEBITO` por banco y el recupero a 30 días. |

Respuesta real de Genie: **pendiente** (workspace).
