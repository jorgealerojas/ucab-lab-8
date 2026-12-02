# UCAB Lab 8: entregas bajo presión

Laboratorio individual de 1 hora y 45 minutos para la Unidad VIII de **Computación en la Nube (INFO-02028)**. El reto consiste en construir y operar una ventanilla digital de entrega de proyectos que absorba un pico de solicitudes, evite comprobantes duplicados y publique una nueva versión mediante un despliegue gradual con rollback verificable.

El procedimiento detallado, los comandos y las evidencias requeridas están exclusivamente en [LAB_GUIDE.md](LAB_GUIDE.md).

## Resultados de aprendizaje

Al finalizar, el estudiante podrá:

1. Seleccionar patrones por el problema que resuelven y explicar sus compromisos.
2. Relacionar requisito, código, pruebas, artefacto, despliegue y telemetría.
3. Explicar por qué una API escalable desacopla cómputo, estado y trabajo pesado.
4. Demostrar idempotencia frente a solicitudes y entregas repetidas.
5. Operar integración y entrega continua con aprobación manual.
6. Diagnosticar un canary rechazado y comprobar el rollback.

## Arquitectura

```text
Cliente -> API Gateway HTTP API -> Lambda API -> SQS FIFO -> Lambda worker -> DynamoDB
                                             \-> CloudWatch           \-> DLQ

S3 source -> CodePipeline -> CodeBuild -> aprobación -> CloudFormation/SAM
                                                    -> CodeDeploy canary
                                                    -> alarma/rollback
```

La API sin estado responde `202 Accepted` y delega el procesamiento. SQS amortigua el pico y desacopla la recepción del trabajo. La deduplicación de la cola reduce repeticiones inmediatas, mientras que la escritura condicional del worker mantiene la corrección ante entregas al menos una vez. Una respuesta parcial de lote reintenta solo los mensajes fallidos y una DLQ aísla mensajes que no pueden procesarse.

## Patrones que se observarán

| Patrón | Aplicación en el laboratorio | Compromiso principal |
|---|---|---|
| Stateless service | Lambda API no conserva sesión local | El estado debe vivir fuera del cómputo |
| Queue-based load leveling | SQS FIFO absorbe variaciones de demanda | El procesamiento pasa a ser asíncrono |
| Idempotent consumer | DynamoDB usa una escritura condicional | Requiere una clave estable y control de duplicados |
| Dead-letter queue | Aísla un mensaje que agota sus reintentos | Exige monitoreo y un proceso de recuperación |
| Canary deployment | Una fracción del tráfico llega a la versión candidata | La liberación tarda más, pero reduce el radio de impacto |

## Servicios de AWS

| Servicio | Función en la solución |
|---|---|
| API Gateway HTTP API | Expone la entrada HTTPS administrada |
| AWS Lambda | Ejecuta la API y el worker con escalado automático |
| Amazon SQS FIFO | Proporciona buffer, orden por estudiante y deduplicación |
| Amazon DynamoDB | Conserva comprobantes y permite escrituras condicionales |
| Amazon S3 | Almacena el código fuente y artefactos del pipeline |
| CodePipeline y CodeBuild | Ejecutan pruebas, build, aprobación y promoción |
| CloudFormation, SAM y CodeDeploy | Definen infraestructura y despliegue canary repetible |
| CloudWatch | Reúne logs, métricas y alarmas para diagnóstico |

## Ciclo de desarrollo ejercitado

El flujo conecta una hipótesis de diseño con código versionado, pruebas automatizadas, empaquetado reproducible, aprobación, despliegue gradual, observación y rollback. Se publican tres configuraciones: una versión base, una versión con un fallo controlado para comprobar la protección y una versión corregida.

## Aislamiento de recursos

Cada ejecución genera un `run_id` aleatorio de 16 dígitos hexadecimales. Los stacks quedan identificados de esta forma:

```text
ucab-lab-8-<identificador>-<run_id>-tooling
ucab-lab-8-<identificador>-<run_id>-app
```

El archivo local `.ucab-lab-8/state.json` conserva la cuenta, región y nombres exactos de los recursos. Los scripts verifican la cuenta y la región, no buscan recursos por prefijos y la limpieza opera únicamente sobre los identificadores registrados.

## Límites de seguridad y costo

- Región obligatoria: `us-east-2`.
- Máximo de 150 solicitudes y concurrencia 20.
- DynamoDB bajo demanda y funciones Lambda de 128 MB.
- Worker con concurrencia máxima 2.
- Sin EC2, ALB, NAT Gateway, RDS ni capacidad aprovisionada.
- Buckets privados, cifrados y versionados.
- Datos ficticios y sin creación de access keys.
- Limpieza obligatoria al finalizar.

## Organización del repositorio

| Ruta | Contenido |
|---|---|
| `LAB_GUIDE.md` | Único paso a paso del laboratorio, preguntas y entregable |
| `app/` | Código de la API, dominio, consulta de estado y worker |
| `infra/` | Aplicación SAM y stack de herramientas de CI/CD |
| `pipeline/` | Especificación del build reproducible en CodeBuild |
| `release/` | Configuraciones base, canary con fallo y canary corregido |
| `scripts/` | Diagnóstico, publicación, observación, experimentos y limpieza |
| `tests/` | Pruebas unitarias y contratos del repositorio |
| `evidence/` | Plantilla opcional para organizar evidencias y respuestas |
| `TROUBLESHOOTING.md` | Soluciones a fallas frecuentes |

Para realizar la práctica, continúe en [LAB_GUIDE.md](LAB_GUIDE.md).
