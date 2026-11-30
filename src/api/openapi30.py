"""Gera a especificacao em OpenAPI 3.0.3, exigida pelo CI da plataforma.

O FastAPI gera OpenAPI 3.1 (JSON Schema 2020-12). As diferencas que aparecem nesta API
sao convertidas aqui: `anyOf [X, null]` vira `nullable: true`, `examples` vira `example`
e `const` vira `enum` de um valor.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi


def _converter(no):
    if isinstance(no, list):
        return [_converter(item) for item in no]
    if not isinstance(no, dict):
        return no
    no = {k: _converter(v) for k, v in no.items()}
    variantes = no.get("anyOf")
    if isinstance(variantes, list) and {"type": "null"} in variantes:
        resto = [v for v in variantes if v != {"type": "null"}]
        del no["anyOf"]
        if len(resto) == 1:
            no.update(resto[0])
        else:
            no["anyOf"] = resto
        no["nullable"] = True
    if isinstance(no.get("examples"), list) and "type" in no:
        no["example"] = no.pop("examples")[0]
    if "const" in no:
        no["enum"] = [no.pop("const")]
    return no


def para_openapi_30(app: FastAPI) -> dict:
    spec = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    spec = _converter(spec)
    spec["openapi"] = "3.0.3"
    return spec
