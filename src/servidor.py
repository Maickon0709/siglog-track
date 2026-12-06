"""Sobe a API em HTTP (8003) e, se houver certificado, tambem em HTTPS (8443) no mesmo processo.

O celular so libera a localizacao (pagina /motorista) em endereco https. Os dois servidores usam o mesmo
app, entao enxergam o mesmo estado em memoria. Certificado: bash scripts/gerar_certificado.sh
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import uvicorn

from src.api.main import app
from src.config import settings

log = logging.getLogger("siglog-track")


async def principal() -> None:
    servidores = [uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=settings.APP_PORT))]
    cert, chave = Path(settings.HTTPS_CERT), Path(settings.HTTPS_KEY)
    if cert.is_file() and chave.is_file():
        # lifespan="off": o consumidor e o monitor ja sobem com o servidor HTTP.
        config = uvicorn.Config(
            app, host="0.0.0.0", port=settings.HTTPS_PORT, ssl_certfile=cert, ssl_keyfile=chave, lifespan="off"
        )
        servidores.append(uvicorn.Server(config))
    else:
        log.warning("HTTPS desligado: sem certificado", extra={"evento": "HttpsDesligado"})

    tarefas = [asyncio.create_task(s.serve()) for s in servidores]
    # Cada servidor captura os sinais por conta propria; quando um para, o outro para junto.
    await asyncio.wait(tarefas, return_when=asyncio.FIRST_COMPLETED)
    for s in servidores:
        s.should_exit = True
    await asyncio.gather(*tarefas, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(principal())
