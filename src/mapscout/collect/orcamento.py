"""Protecao por tentativa HTTP usando a auditoria e quota ja existentes."""

import asyncio
from threading import Lock
from time import monotonic

from sqlalchemy.engine import Engine

from mapscout.db.repo import concluir_api_call, reservar_api_call
from mapscout.sources.places_api import Dormir, RegistroChamada

_intervalos: dict[str, float] = {}
_trava_intervalos = Lock()


class OrcamentoPlaces:
    """Reserva quota no SQLite e coordena intervalos de HTTP no processo atual."""

    def __init__(self, engine: Engine, teto: int, rps: float, dormir: Dormir) -> None:
        """Mantem configuracoes existentes e espera injetavel para os testes."""
        self.engine = engine
        self.teto = teto
        self.rps = rps
        self.dormir = dormir
        self.chamadas = 0

    async def aguardar(self) -> None:
        """Aplica rate limit tambem a paginas e retries, sem lock durante HTTP."""
        if self.rps <= 0:
            return
        chave = str(self.engine.url)
        if self.engine.url.database in (None, "", ":memory:"):
            chave += str(id(self.engine))
        with _trava_intervalos:
            agora = monotonic()
            instante = max(agora, _intervalos.get(chave, agora))
            _intervalos[chave] = instante + 1 / self.rps
        if instante > agora:
            await self.dormir(instante - agora)

    def reservar(self, field_mask: str) -> int:
        """Reserva a tentativa antes do envio, sem ultrapassar teto concorrente."""
        identificador = reservar_api_call(self.engine, self.teto, field_mask)
        self.chamadas += 1
        return identificador

    def concluir(self, identificador: int, registro: RegistroChamada) -> None:
        """Finaliza auditoria em transacao independente dos resultados da celula."""
        concluir_api_call(self.engine, identificador, registro)

    async def reservar_async(self, field_mask: str) -> int:
        """Aguarda a reserva fora do loop, inclusive durante cancelamento."""
        reserva = asyncio.create_task(
            asyncio.to_thread(reservar_api_call, self.engine, self.teto, field_mask)
        )
        try:
            identificador = await asyncio.shield(reserva)
        except asyncio.CancelledError:
            while not reserva.done():
                try:
                    await asyncio.shield(reserva)
                except asyncio.CancelledError:
                    continue
            reserva.result()
            self.chamadas += 1
            raise
        self.chamadas += 1
        return identificador

    async def concluir_async(
        self, identificador: int, registro: RegistroChamada
    ) -> None:
        """Nao libera a operacao antes do commit da auditoria em andamento."""
        escrita = asyncio.create_task(
            asyncio.to_thread(self.concluir, identificador, registro)
        )
        try:
            await asyncio.shield(escrita)
        except asyncio.CancelledError:
            while not escrita.done():
                try:
                    await asyncio.shield(escrita)
                except asyncio.CancelledError:
                    continue
            escrita.result()
            raise
