# Troubleshooting

## `doctor.sh` rechaza la región

```bash
export AWS_REGION=us-east-2
export AWS_DEFAULT_REGION=us-east-2
```

No continúe si ambas variables no coinciden.

## El tooling stack falla en IAM

La cuenta no permite crear los roles con los permisos definidos. No agregue permisos administrativos. Guarde los eventos del stack y elimine el stack fallido antes de solicitar soporte.

## `approve-release.sh` no encuentra token

Revise CodePipeline. La etapa Build probablemente falló o todavía se ejecuta. Consulte los logs de CodeBuild; no vuelva a publicar hasta comprender la fase fallida.

## El pipeline queda en Source

Confirme que `publish-release.sh` subió `source/source.zip` al bucket guardado y que inició una ejecución. El pipeline no sondea S3 automáticamente para evitar ejecuciones accidentales.

## El endpoint devuelve 400

Compruebe `Idempotency-Key`, `student_id`, JSON válido y SHA-256 de 64 caracteres. Una respuesta 400 controlada no es un error de runtime Lambda.

## El `GET` devuelve 404

Puede representar consistencia eventual: el worker aún no creó el comprobante. Consulte la cola y vuelva a intentar. Si persiste, revise logs del worker y DLQ.

## El poison no aparece en DLQ

Espere 70–90 segundos. Cada recepción queda oculta durante el visibility timeout y debe agotar dos intentos.

## El canary defectuoso termina con éxito

No presente esa ejecución como rollback. CodeDeploy promovió la candidata antes de observar la alarma.

Revise el historial de la alarma y busque `controlled_canary_fault` en `/aws/lambda/ucab8-<run_id>-api`. Si la alarma cambió después del deployment, el probe comenzó demasiado tarde.

Espere que la alarma vuelva a `OK`. Publique `release/release.json` para restaurar la base y repita el experimento defectuoso. Ejecute el probe inmediatamente después de aprobar.

## El probe expira esperando el canary

CodeDeploy no configuró el reparto dentro del límite. Revise **Deploy**, los eventos del stack y el deployment de CodeDeploy.

No ejecute probes después de que el pipeline termine. Ya no existiría un reparto 90/10 que validar.

## El canary sano tarda

`Canary10Percent5Minutes` mantiene 10 % durante cinco minutos antes de completar. No cancele un despliegue sano solo porque permanece en progreso.

Si sigue inmediatamente a un rollback, confirme primero que la alarma volvió a `OK`. Una alarma todavía activa detiene también una versión corregida.

## Cleanup informa bucket no vacío

Detenga primero el pipeline. Ejecute nuevamente `cleanup-lab.sh`; el script elimina versiones y delete markers de los dos buckets exactos antes de eliminar tooling.

## CloudFormation indica que el rol es inválido o no puede asumirse

Este error aparece cuando el stack de aplicación todavía conserva como *service role* un rol de IAM que ya fue eliminado durante una limpieza parcial. Actualizar el repositorio no desvincula el stack ni modifica recursos de AWS.

No use **Force delete stack** ni seleccione recursos para retener. Desde la raíz del repositorio, con la misma cuenta y región del laboratorio, ejecute:

```bash
./scripts/recover-cleanup.sh
```

El script verifica el estado local, crea un rol temporal con el alcance del rol de despliegue y restringe las operaciones IAM al `run_id`. Después lo pasa explícitamente a CloudFormation para eliminar el stack de aplicación, elimina el rol temporal y completa la limpieza normal. Espere el mensaje `Cleanup completado` y confirme que ya no existen los nombres exactos de los stacks.
