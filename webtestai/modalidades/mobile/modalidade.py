"""
Modalidade Mobile: liga o mapeador (Appium), o catálogo, o validador, os geradores e o motor
ao contrato nucleo.contratos.Modalidade. O núcleo não muda: é a terceira modalidade no mesmo molde.
"""
import json
from pathlib import Path
from typing import Optional

from nucleo.contratos import Alvo, Inventario, PedidoExecucao
from modalidades.mobile import aparelho, catalogo, validador, motor as _motor
from modalidades.mobile.geradores import FRAMEWORKS, build_tests, regenerate


def inventario_de(app: dict) -> Inventario:
    alvos = [Alvo(uid=e["uid"], tipo=e["tipo"], rotulo=e["rotulo"], contexto=",".join(e.get("telas", [])),
                  localizadores={"android": e["localizador"]},
                  extras={k: e[k] for k in ("item", "leva_a", "senha") if e.get(k)})
             for e in app["elementos"]]
    meta = {"url": app.get("app") or app.get("pacote", ""), "titulo": app.get("pacote", ""),
            "telas": [{"id": t["id"], "titulo": t["titulo"]} for t in app["telas"]], "login": app.get("login"),
            "plataforma": "android"}
    return Inventario(modalidade="mobile", alvos=alvos, meta=meta, fonte=app)


class MotorMobile:
    def validar(self, framework: str, arquivo: Path, pasta: Path) -> bool:
        return _motor.validate(framework, arquivo, pasta)

    def executar(self, pedido: PedidoExecucao) -> bool:
        return _motor.execute_any(pedido.framework, pedido.arquivo, pedido.pasta, pedido.pausa_ms)

    def ler_resultado(self, pasta: Path, framework: str) -> list:
        return _motor.read_results(pasta, framework)

    def comando(self, pedido: PedidoExecucao):
        """Sem efeito colateral: o comando passa por um lançador que sobe o Appium e liga o aparelho."""
        if _motor.faltando(pedido.framework):
            return None
        return _motor.build_run(pedido.framework, pedido.arquivo, pedido.pasta, only=pedido.cenarios,
                                pausa_ms=pedido.pausa_ms)


class ModalidadeMobile:
    nome = "mobile"
    frameworks = FRAMEWORKS
    motor = MotorMobile()

    def verificar_ambiente(self, framework: Optional[str] = None, escopo: Optional[dict] = None) -> list:
        falta = _motor.faltando(framework or "robot")
        out = [f"Instale: pip install {' '.join(falta)}"] if falta else []
        return out + [p for p in aparelho.pendencias(escopo) if not p.startswith("Instale")]

    def mapear(self, escopo: dict, navegador: str = "", visivel: bool = False) -> Inventario:
        from modalidades.mobile.mapeador import mapear
        return inventario_de(mapear(escopo))

    def salvar_inventario(self, inventario: Inventario, pasta: Path) -> None:
        """telas.json (texto) e telas/T1.png... (prints de cada tela, para conferir o mapeamento)."""
        from modalidades.mobile.mapeador import salvar_prints
        salvar_prints(inventario.fonte, pasta)
        (Path(pasta) / "telas.json").write_text(json.dumps(inventario.fonte, ensure_ascii=False, indent=1),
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
