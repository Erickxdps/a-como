"""Bajar archivos con cuidado: identificarse, limitar el tamano y reintentar solo lo que vale la pena."""

import time

import httpx

AGENTE = "a-como/1.0 (observatorio de precios de alimentos de Bolivia; proyecto educativo)"
TOPE = 25 * 1024 * 1024
REINTENTAR = {429, 500, 502, 503, 504}


class NoSePudoBajar(Exception):
    pass


def bajar(url, *, cliente=None, intentos=3, dormir=time.sleep):
    propio = cliente is None
    cliente = cliente or httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": AGENTE})
    try:
        for intento in range(1, intentos + 1):
            espera = 2**intento
            try:
                with cliente.stream("GET", url) as r:
                    if r.status_code == 200:
                        partes, total = [], 0
                        for parte in r.iter_bytes():
                            total += len(parte)
                            if total > TOPE:
                                raise NoSePudoBajar(f"El archivo pasa de {TOPE // 1024 // 1024} MB")
                            partes.append(parte)
                        return b"".join(partes)
                    motivo = f"respondio {r.status_code}"
                    if r.status_code not in REINTENTAR:
                        raise NoSePudoBajar(motivo)
                    if r.headers.get("retry-after", "").isdigit():
                        espera = min(int(r.headers["retry-after"]), 60)
            except httpx.TransportError as e:
                motivo = f"fallo la conexion ({type(e).__name__})"
            if intento < intentos:
                dormir(espera)
        raise NoSePudoBajar(f"{motivo} despues de {intentos} intentos")
    finally:
        if propio:
            cliente.close()
