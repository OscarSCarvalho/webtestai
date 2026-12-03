"""
Modalidade API: liga o mapeador (OpenAPI), o catálogo, o validador, os geradores e o motor
ao contrato nucleo.contratos.Modalidade. O núcleo não muda: é a prova de que o contrato
serve para algo diferente da Web.
"""
import json
from pathlib import Path
from typing import Optional

from nucleo.contratos import Alvo, Inventario, PedidoExecucao
from modalidades.api import catalogo, validador, motor as _motor
from modalidades.api.geradores import FRAMEWORKS, build_tests, regenerate


def inventario_de(api: dict) -> Inventario:
    alvos = [Alvo(uid=o["uid"], tipo="operação", rotulo=f"{o['metodo']} {o['caminho']}", contexto=o["resumo"],
                  localizadores={"api": {"metodo": o["metodo"], "caminho": o["caminho"]}}, extras=o)
             for o in api["operacoes"]]
    return Inventario(modalidade="api", alvos=alvos,
                      meta={"url": api["base_url"], "titulo": api["titulo"], "formato": api["formato"]}, fonte=api)


class MotorApi:
    def validar(self, framework: str, arquivo: Path, pasta: Path) -> bool:
        return _motor.validate(framework, arquivo, pasta)

    def executar(self, pedido: PedidoExecucao) -> bool:
        return _motor.execute_any(pedido.framework, pedido.arquivo, pedido.pasta)

    def ler_resultado(self, pasta: Path, framework: str) -> list:
        return _motor.read_results(pasta, framework)

    def comando(self, pedido: PedidoExecucao):
        return _motor.build_run(pedido.framework, pedido.arquivo, pedido.pasta, only=pedido.cenarios)


class ModalidadeApi:
    nome = "api"
    frameworks = FRAMEWORKS
    motor = MotorApi()

    def verificar_ambiente(self, framework: Optional[str] = None) -> list:
        falta = _motor.faltando(framework or "robot")
        return [f"Instale: pip install {' '.join(falta)}"] if falta else []

    def mapear(self, escopo: dict, navegador: str = "", visivel: bool = False) -> Inventario:
        from core import logger
        from modalidades.api.mapeador import mapear
        logger.step(1, "Lendo o OpenAPI")
        api = mapear(escopo.get("openapi", ""), escopo.get("url", ""))
        logger.success(f"{api['formato']}: {api['titulo'] or '(sem título)'}, {len(api['operacoes'])} operação(ões)")
        return inventario_de(api)

    def salvar_inventario(self, inventario: Inventario, pasta: Path) -> None:
        """operacoes.json (formato comum) e openapi.json (cópia do original, para a checagem de contrato)."""
        spec = inventario.fonte.pop("_spec", None)
        if spec is not None:
            (Path(pasta) / "openapi.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
        (Path(pasta) / "operacoes.json").write_text(json.dumps(inventario.fonte, ensure_ascii=False, indent=1),
                                                   encoding="utf-8")

    def instrucoes_ia(self) -> str:
        return catalogo.SYSTEM_PROMPT

    def schema_plano(self) -> dict:
        return catalogo.PLANO_SCHEMA

    def conteudo_ia(self, inventario: Inventario, escopo: dict) -> str:
        return catalogo.conteudo_ia(inventario.fonte, escopo)

    def plano_padrao(self, inventario: Inventario) -> dict:
        return validador.default_plan(inventario.fonte)

    def validar(self, plano: dict, inventario: Inventario, escopo: dict) -> dict:
        return validador.validate_plan(plano, inventario.fonte, escopo)

    def gerar(self, plano: dict, inventario: Inventario, escopo: dict, framework: str, pasta: Path) -> Path:
        return build_tests(framework, plano, inventario.fonte, escopo, pasta)

    def regenerar(self, pasta: Path, framework: str, forcar: bool = False) -> Path:
        return regenerate(pasta, framework, forcar)
