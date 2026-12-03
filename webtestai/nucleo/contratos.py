"""
Contratos da plataforma.

O núcleo (orquestrador, IA, resultados, relatório) só conhece estas estruturas.
Cada modalidade (Web hoje; API e Mobile nas próximas fases) implementa `Modalidade`
e devolve os dados nestes formatos. Uma modalidade nova é um módulo a mais,
não uma mudança no núcleo.

iOS: a plataforma do aparelho é um dado (perfil), nunca um motor separado.
Nenhum código de execução iOS existe até haver Mac ou device farm (decisão D8).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Protocol, runtime_checkable


# ── Inventário: o que a IA pode citar no plano ───────────────────────────────
@dataclass
class Alvo:
    uid: str                         # E12, OP3, T7: o que a IA cita no plano
    tipo: str                        # botão, campo, link, operação...
    rotulo: str                      # texto que a IA lê
    contexto: str = ""               # página, endpoint ou tela onde está
    localizadores: dict = field(default_factory=dict)   # {"web": ...} | {"android": ..., "ios": ...}
    extras: dict = field(default_factory=dict)          # opções de combo, schema da resposta etc.


@dataclass
class Inventario:
    modalidade: str                  # "web" | "api" | "mobile"
    alvos: list[Alvo]
    meta: dict = field(default_factory=dict)            # login, base URL, perfil do aparelho...
    fonte: Any = None                # objeto nativo da modalidade (Web: PageScrapeResult)

    def por_uid(self, uid: str) -> Optional[Alvo]:
        return next((a for a in self.alvos if a.uid == uid), None)


# ── IA ───────────────────────────────────────────────────────────────────────
@dataclass
class PedidoIA:
    """O que qualquer provedor de IA recebe. O provedor traduz para o formato dele."""
    instrucoes: str                  # papel e regras (system prompt)
    conteudo: str                    # escopo + inventário + catálogo, em texto
    schema: dict                     # JSON Schema padrão do plano
    inventario: Optional[Inventario] = None   # para provedores locais/simulados e registro


@dataclass
class RespostaIA:
    plano: dict
    provedor: str
    modelo: str = ""
    tokens_entrada: int = 0
    tokens_saida: int = 0


# ── Execução ─────────────────────────────────────────────────────────────────
@dataclass
class PedidoExecucao:
    """Tudo que um motor precisa para rodar, sem ler nada da tela."""
    framework: str
    arquivo: Path                    # teste gerado (ex.: scenarios.robot)
    pasta: Path                      # pasta da execução
    navegador: str = "chromium"
    visivel: bool = False            # navegador/aparelho visível
    pausa_ms: int = 0                # velocidade (pausa entre ações)
    cenarios: Optional[list] = None  # nomes escolhidos; None = todos
    perfil_aparelho: Optional[dict] = None   # Mobile: plataforma, endereço do Appium, capabilities


@dataclass
class Resultado:
    """Formato comum de resultado, igual para todas as modalidades e frameworks."""
    nome: str
    passou: bool
    tempo: float = 0.0
    mensagem: str = ""
    evidencias: list = field(default_factory=list)   # prints, logs, respostas HTTP

    @classmethod
    def de_dict(cls, d: dict) -> "Resultado":
        return cls(nome=d.get("nome", ""), passou=bool(d.get("passou")), tempo=float(d.get("tempo") or 0),
                   mensagem=d.get("mensagem", "") or "", evidencias=list(d.get("evidencias") or []))


# ── Interfaces que cada modalidade implementa ────────────────────────────────
@runtime_checkable
class Motor(Protocol):
    def validar(self, framework: str, arquivo: Path, pasta: Path) -> bool: ...
    def executar(self, pedido: PedidoExecucao) -> bool: ...
    def ler_resultado(self, pasta: Path, framework: str) -> list[dict]: ...
    def comando(self, pedido: PedidoExecucao): ...      # (cmd, pasta, env) para a fila; None = não instalado


@runtime_checkable
class Modalidade(Protocol):
    nome: str
    frameworks: dict                 # chave -> {"nome", "arquivo", ...}
    motor: Motor

    def verificar_ambiente(self, framework: Optional[str] = None) -> list[str]: ...
    def mapear(self, escopo: dict, navegador: str, visivel: bool) -> Inventario: ...
    def salvar_inventario(self, inventario: Inventario, pasta: Path) -> None: ...
    def instrucoes_ia(self) -> str: ...
    def schema_plano(self) -> dict: ...
    def conteudo_ia(self, inventario: Inventario, escopo: dict) -> str: ...
    def plano_padrao(self, inventario: Inventario) -> dict: ...
    def validar(self, plano: dict, inventario: Inventario, escopo: dict) -> dict: ...
    def gerar(self, plano: dict, inventario: Inventario, escopo: dict, framework: str, pasta: Path) -> Path: ...
    def regenerar(self, pasta: Path, framework: str, forcar: bool = False) -> Path: ...   # outro framework, sem IA
