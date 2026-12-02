# Guía del laboratorio: entregas bajo presión

**Duración:** 1 h 45 min

**Región:** `us-east-2` (Ohio)

**Modalidad:** individual

## Reto

Una ventanilla recibe proyectos durante los minutos previos al cierre. Debe aceptar rápidamente el trabajo, tolerar reintentos sin duplicar comprobantes y publicar cambios sin enviar inmediatamente todo el tráfico a una versión nueva.

No se busca medir la capacidad máxima de AWS. El objetivo es responder con evidencia:

> ¿Qué decisiones permiten entregar software útil y confiable bajo picos y cambios?

## Entregable y evidencias

Entregue un documento de formato libre que contenga las capturas necesarias de cada paso, una explicación breve de lo observado y las respuestas a las preguntas de esta guía. Puede usar `evidence/evidence-template.md` como estructura opcional.

El documento debe mostrar como mínimo:

1. `run_id` y nombres completos de ambos stacks.
2. Diagnóstico local y validación de templates completados.
3. Dos respuestas con la misma clave y el mismo `submission_id`.
4. Comprobante `receipt_ready` en DynamoDB o mediante `GET`.
5. Resultado de la carga y profundidad de la cola.
6. Mensaje controlado visible en la DLQ.
7. Canary fallido, alarma y rollback.
8. Canary corregido y limpieza final.

No incluya credenciales, cookies, tokens ni datos reales en comandos o capturas.

## 0–7 min — Requisito e hipótesis

Antes de desplegar, complete esta tabla en su informe:

| Síntoma | Patrón candidato | Evidencia esperada | Costo o compromiso |
|---|---|---|---|
| La API espera el procesamiento | | | |
| El cliente reintenta | | | |
| Un mensaje siempre falla | | | |
| Una versión nueva regresa errores | | | |

Defina también dos SLI: uno que represente la experiencia del usuario y otro que represente saturación interna.

## 7–17 min — Preparar y diagnosticar

Abra AWS CloudShell y seleccione la región Ohio.

1. Configure la región que usarán los comandos de AWS CLI. Este valor evita crear recursos en otra región. El comando no imprime salida si se ejecuta correctamente.

```bash
export AWS_REGION=us-east-2
```

2. Configure el valor alternativo que también consulta AWS CLI. Debe coincidir con el anterior y tampoco produce salida.

```bash
export AWS_DEFAULT_REGION=us-east-2
```

3. Descargue el repositorio en CloudShell. Espere mensajes de progreso y la creación del directorio `ucab-lab-8`.

```bash
git clone https://github.com/jorgealerojas/ucab-lab-8.git
```

4. Entre en el directorio descargado. El prompt debe quedar ubicado dentro de `ucab-lab-8`.

```bash
cd ucab-lab-8
```

5. Ejecute el diagnóstico. El script comprueba herramientas y credenciales, crea `.venv`, instala dependencias, corre pruebas y valida los templates sin crear recursos. Espere la identidad de AWS, los resultados de `pytest` y el mensaje `Diagnostico completado.`.

```bash
./scripts/doctor.sh
```

Capture el resultado exitoso de las pruebas y de la validación.

## 17–30 min — Tooling y versión base

Elija un identificador personal de 3 a 12 caracteres en minúsculas, usando letras, números o guiones. En los ejemplos se usa `estudiante07`; sustitúyalo por el suyo y mantenga el mismo valor durante toda la práctica.

1. Cree el stack de tooling. El script genera un `run_id` único, despliega buckets, roles, CodeBuild y CodePipeline, y guarda los identificadores exactos en `.ucab-lab-8/state.json`. Espere los mensajes de CloudFormation y tres líneas con `Run ID`, `Tooling stack` y `App stack`.

```bash
./scripts/bootstrap-lab.sh estudiante07
```

Al crear el pipeline, AWS inicia automáticamente una primera ejecución aunque el bucket de código todavía esté vacío. Por eso puede aparecer una ejecución con trigger `CreatePipeline` que falla inmediatamente en **Source** y muestra `The object with key 'source/source.zip' returned a Forbidden error`. En este momento ese fallo es normal: no significa que el stack haya fallado y no debe borrar ni volver a desplegar los recursos. Ignore únicamente esa ejecución inicial y continúe con el paso 2, que cargará el ZIP e iniciará una ejecución nueva. Un fallo en cualquier ejecución posterior no debe ignorarse.

2. Empaquete y publique la versión base. El script valida `release/release.json`, sube un ZIP reproducible e inicia el pipeline. Espere el nombre del pipeline y su `Execution ID`; necesitará ambos para reconocer esta ejecución.

```bash
./scripts/publish-release.sh release/release.json
```

3. Compruebe que el build realmente terminó antes de aprobar. Ejecute el siguiente comando para ver una tabla con las etapas del pipeline. Debe observar `Source: Succeeded`, `Build: Succeeded` y `Approve: InProgress`. Si `Build` todavía aparece como `InProgress`, espere y vuelva a consultar; si aparece `Failed`, no apruebe.

```bash
./scripts/status.sh
```

También debe saber comprobarlo en la consola de AWS:

- Confirme que la consola está en **Ohio (`us-east-2`)**.
- Abra **Developer Tools > CodePipeline > Pipelines** y busque el nombre que imprimió `publish-release.sh`, con formato `ucab8-<run_id>-delivery`.
- Abra ese pipeline y localice la ejecución cuyo identificador coincide con el `Execution ID` impreso. Las etapas **Source** y **Build** deben estar en verde con estado `Succeeded`; **Approve** debe indicar que espera aprobación.
- Para inspeccionar el build, abra los detalles de la acción **Build / TestAndPackage**. También puede ir a **Developer Tools > CodeBuild > Build projects**, abrir `ucab8-<run_id>-build` y seleccionar el build más reciente.
- En CodeBuild, `Latest build status` debe mostrar `Succeeded`. Dentro del build, revise **Phase details** para confirmar que las fases terminaron y **Build logs** para ver `pytest`, Ruff, el empaquetado SAM y cualquier error.

No pulse **Start build** en CodeBuild: la ejecución correcta debe haber sido iniciada por CodePipeline. Si el build falló, conserve la evidencia, revise la primera fase fallida y sus logs antes de volver a publicar.

4. Apruebe la liberación únicamente después de comprobar el build. El script registra la aprobación manual sobre la ejecución activa. Espere `Liberacion aprobada.`.

```bash
./scripts/approve-release.sh
```

5. Espere la terminación del pipeline. El script consulta específicamente el `Execution ID` guardado y muestra actualizaciones como `Pipeline <id>: InProgress`. No continúe hasta que esa misma ejecución termine en `Succeeded`.

```bash
./scripts/wait-pipeline.sh
```

6. Confirme visualmente el despliegue. Regrese al pipeline en la consola y verifique que **Source**, **Build**, **Approve** y **Deploy** estén en verde con estado `Succeeded`. Después abra **CloudFormation > Stacks**, busque el nombre exacto del `App stack` impreso por `bootstrap-lab.sh` y compruebe que tenga estado `CREATE_COMPLETE`.

Si **Deploy** falla, abra los detalles de la acción **Deploy / DeployApplication** y luego la pestaña **Events** del stack de aplicación. Identifique el primer recurso con error; no inicie otro pipeline hasta comprenderlo.

El comando siguiente ofrece una segunda comprobación desde CloudShell. Debe mostrar todas las etapas en `Succeeded` y el stack en `CREATE_COMPLETE`.

```bash
./scripts/status.sh
```

7. Lea desde CloudFormation la URL pública de API Gateway y guárdela en la variable `ENDPOINT`. Esta es la dirección HTTPS que utilizará como entrada pública para todas las solicitudes del laboratorio. El comando no imprime la URL porque la asigna a la variable.

```bash
ENDPOINT="$(./scripts/get-url.sh)"
```

8. Compruebe el valor guardado. Debe aparecer la URL pública HTTPS de API Gateway.

```bash
echo "$ENDPOINT"
```

Capture el `run_id`, los nombres de los stacks, el pipeline exitoso y el endpoint.

## 30–46 min — Misión autónoma 1: demostrar idempotencia

En esta sección debe investigar y construir los comandos HTTP. Puede usar `curl`, Python, la consola de AWS, la ayuda de AWS CLI y documentación oficial.

El contrato de la API es:

- Método: `POST`.
- Ruta: `/submissions`.
- Cabecera: `Idempotency-Key`, de 8 a 128 caracteres.
- Cuerpo JSON: `student_id` y `artifact_sha256`.
- `student_id`: de 3 a 32 caracteres en minúsculas, números o guiones.
- `artifact_sha256`: exactamente 64 caracteres hexadecimales.
- Respuesta esperada: HTTP `202`.

Construya una solicitud válida, repítala con la misma clave y demuestre que ambas respuestas contienen el mismo `submission_id`. Después consulte `GET /submissions/{submission_id}` hasta obtener el estado `receipt_ready`.

Localice además:

- la cola principal y su DLQ;
- el registro correspondiente en DynamoDB;
- un log que contenga `submission_accepted`;
- un log que contenga `receipt_created`.

Documente qué comando construyó, qué hace cada opción importante y qué respuesta obtuvo. Antes de continuar debe tener tres evidencias: el mismo identificador en ambas respuestas, un solo comprobante y ausencia de un efecto duplicado.

## 46–60 min — Pico controlado

1. Genere 100 solicitudes con concurrencia 10. El script crea valores distintos, mide latencias y limita la carga para proteger los créditos. Reemplace `estudiante07` por el identificador usado al crear el stack. Espere `accepted=100`, `errors=0` y las métricas `mean`, `p50` y `p95`.

```bash
python3 scripts/load_test.py "$ENDPOINT" --student estudiante07 --requests 100 --concurrency 10
```

2. Consulte el pipeline, el stack y los contadores aproximados de SQS. Espere tablas con el estado de cada etapa, el estado de CloudFormation y la cantidad de mensajes visibles o en proceso.

```bash
./scripts/status.sh
```

Anote la tasa de aceptación, p50 y p95. Observe si la cola acumula trabajo y confirme después que el worker la drena. Estas 100 solicitudes son un experimento controlado, no una prueba de capacidad máxima.

## 60–70 min — Reintento, lote parcial y DLQ

1. Inyecte un mensaje que viola deliberadamente el contrato del worker. Espere la confirmación del identificador enviado; el mensaje no debe bloquear los mensajes válidos del lote.

```bash
./scripts/inject-poison.sh
```

Espere al menos 70 segundos para que SQS agote los intentos configurados.

2. Consulte nuevamente los estados y contadores. La DLQ debe mostrar al menos un mensaje disponible.

```bash
./scripts/status.sh
```

Explique por qué los mensajes válidos continúan, por qué el mensaje inválido se reintenta y por qué finalmente llega a la DLQ.

## 70–83 min — Canary rechazado

1. Publique una configuración que activa un fallo solo para probes en la candidata. Anote el nuevo `Execution ID`.

```bash
./scripts/publish-release.sh release/canary-fault.json
```

En **CodeBuild > Build projects**, abra `ucab8-<run_id>-build`. Espere hasta que `Latest build status` cambie de `In progress` a `Succeeded`.

Si el build falla, revise **Phase details** y **Build logs**. No apruebe esa liberación.

2. Compruebe la ejecución antes de aprobar.

```bash
./scripts/status.sh
```

La ejecución correcta debe mostrar **Source** y **Build** en `Succeeded`. **Approve** debe estar esperando aprobación.

Apruebe la liberación:

```bash
./scripts/approve-release.sh
```

Cuando aparezca `Liberacion aprobada.`, pase inmediatamente al paso 3. No espere que CodeDeploy termine ni haga una pausa para buscar el deployment en la consola.

3. Inicie el probe. El script esperará por sí mismo hasta que CodeDeploy active el reparto 90/10.

```bash
python3 scripts/canary_probe.py "$ENDPOINT" --seconds 120 --expect-errors
```

Primero aparecerá `Esperando trafico canary...`. No interrumpa el comando.

Cuando aparezca `Canary activo`, el mensaje mostrará:

- versión estable;
- versión candidata;
- `peso_candidata=10%`.

Mientras el probe sigue activo, abra **CodeDeploy > Applications** en Ohio (`us-east-2`). El deployment debe mostrar:

- plataforma **AWS Lambda**;
- estrategia `CodeDeployDefault.LambdaCanary10Percent5Minutes`;
- estado `In progress`;
- versiones estable y candidata.

Los nombres físicos también están en **CloudFormation > App stack > Resources**. Filtre por `AWS::CodeDeploy::Application` y `AWS::CodeDeploy::DeploymentGroup`.

Si no aparece el deployment después de `Canary activo`, confirme la región y revise los recursos del stack.

Para observar las solicitudes, abra **CloudWatch > Logs > Log management** y el grupo `/aws/apigateway/ucab8-<run_id>`. Seleccione el stream más reciente y use **Start tailing**.

Busque `routeKey: POST /submissions`. Debe observar respuestas `202` y algunas `5xx` con timestamps de la ejecución actual.

El script solo termina correctamente cuando se cumplen ambas condiciones:

- `errors` es mayor que cero;
- la alarma asociada llega a `ALARM` antes de que la candidata sea promovida.

La salida final debe incluir `Alarma confirmada: ...=ALARM`. Si el pipeline termina o la candidata llega a 100 % antes, el script devuelve error y explica la causa.

4. Espere el estado final del pipeline.

```bash
./scripts/wait-pipeline.sh
```

El resultado esperado es `Failed` y un código de salida distinto de cero. Capture la ejecución fallida, la alarma y la evidencia del rollback.

## 83–95 min — Misión autónoma 2: diagnosticar y corregir

Investigue mediante CodePipeline, CodeDeploy, Lambda, CloudWatch, CloudFormation o AWS CLI y determine:

1. versión estable y versión candidata;
2. porcentaje de tráfico dirigido al canary;
3. alarma que cambió de estado;
4. log que contiene `controlled_canary_fault`;
5. estado final del alias y del stack;
6. evidencia de que la versión anterior volvió a atender.

No publique la corrección mientras la alarma anterior continúe en `ALARM`. Compruebe que regresó a `OK`; de lo contrario, CodeDeploy puede rechazar una versión sana por una señal anterior.

Después de explicar el rollback, continúe:

1. Publique la configuración corregida. Espere un nuevo `Execution ID`. La publicación inicia otro build; no continúe mientras CodeBuild muestre `In progress`.

```bash
./scripts/publish-release.sh release/canary-healthy.json
```

Abra **Developer Tools > CodeBuild > Build projects** y localice `ucab8-<run_id>-build`. La siguiente pantalla muestra el estado que obliga a esperar; el nombre exacto será diferente en cada ejecución:

![CodeBuild muestra el build de la corrección en progreso](docs/images/mision-2-codebuild-en-progreso.png)

Actualice la pantalla hasta que `Latest build status` cambie de `In progress` a `Succeeded`. Si cambia a `Failed`, abra el build más reciente y revise **Phase details** y **Build logs**. No ejecute la aprobación con un build fallido o todavía activo.

2. Confirme que **Source** y **Build** están en `Succeeded`, y que **Approve** espera aprobación. Después apruebe:

```bash
./scripts/approve-release.sh
```

3. Inmediatamente después de aprobar, valide la candidata corregida:

```bash
python3 scripts/canary_probe.py "$ENDPOINT" --seconds 60 --expect-no-errors
```

El script espera el reparto canary y envía probes durante un minuto. Debe finalizar con `errors=0` y `Canary sano confirmado`.

Si aparece un error `5xx`, una alarma o una promoción prematura, el comando termina con error. Revise los logs antes de continuar.

4. Espere el pipeline. `Canary10Percent5Minutes` mantiene 10 % del tráfico durante cinco minutos antes de completar, por lo que el estado puede permanecer `InProgress`. La ejecución corregida debe terminar en `Succeeded`.

```bash
./scripts/wait-pipeline.sh
```

Mientras finaliza el despliegue, responda las preguntas siguientes.

## Preguntas del informe

Responda de forma puntual y apoye cada respuesta con la evidencia obtenida:

1. ¿Qué tres evidencias demuestran que dos solicitudes generaron un solo comprobante?
2. ¿Por qué el worker debe ser idempotente aunque la cola sea FIFO?
3. ¿Qué indicador observado representa experiencia del usuario y cuál representa saturación interna?
4. ¿Qué alarma causó el rollback, qué versiones participaron y cuánto tardó la recuperación?
5. ¿Por qué este flujo implementa entrega continua, pero no despliegue continuo?
6. Elija Cache-Aside o Circuit Breaker: ¿por qué no se implementó y qué evidencia justificaría agregarlo?

## 95–105 min — Verificar y limpiar

1. Ejecute una comprobación integral antes de borrar los recursos. El script valida el estado del stack, envía una solicitud, consulta su comprobante y muestra el endpoint, el `submission_id` y el número actual de registros. Espere `Verificacion integral completada.`.

```bash
./scripts/verify-lab.sh
```

2. Elimine la aplicación y el tooling. El script detiene la ejecución registrada, elimina el stack de aplicación, vacía únicamente los dos buckets registrados, elimina el stack de tooling y borra el estado local. Espere `Cleanup completado` con los nombres exactos de ambos stacks.

```bash
./scripts/cleanup-lab.sh
```

Si CloudFormation informa que el rol `ucab8-<run_id>-cloudformation` es inválido o no puede asumirse, no fuerce la eliminación. Siga la recuperación específica de [TROUBLESHOOTING.md](TROUBLESHOOTING.md#cloudformation-indica-que-el-rol-es-inválido-o-no-puede-asumirse).

Verifique en CloudFormation que los dos nombres exactos ya no existan y agregue la captura final al informe.

## Revisión antes de entregar

Confirme que su documento de formato libre incluye:

- las capturas necesarias de cada paso;
- la explicación de lo observado, no solo imágenes;
- los comandos construidos en las misiones autónomas y su propósito;
- las seis respuestas de la sección **Preguntas del informe**;
- la evidencia de limpieza sin información sensible.
