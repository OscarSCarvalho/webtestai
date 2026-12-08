"""
Orquestrador: conduz um teste do escopo ao relatório, para qualquer modalidade.

  mapear -> planejar (IA ou plano padrão) -> validar -> gerar -> validar o arquivo -> executar -> relatório

Assumiu o fluxo que ficava em main.py (Fase 1). As interfaces (linha de comando e tela)
só chamam executar(); a lógica de cada modalidade fica em modalidades/<nome>/.
"""
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import yaml

from core import logger
from core.scope import load_scope
from config.settings import REPORTS_DIR, DEFAULT_BROWSER
from nucleo.contratos import Inventario, PedidoExecucao
from nucleo.segredos import proteger_escopo
from ia import adaptador, planejador
from modalidades.web.modalidade import ModalidadeWeb
from modalidades.api.modalidade import ModalidadeApi
from modalidades.mobile.modalidade import ModalidadeMobile

MODALIDADES = {"web": ModalidadeWeb(), "api": ModalidadeApi(), "mobile": ModalidadeMobile()}


def modalidade_da_pasta(pasta: Path) -> str:
    """'web', 'api' ou 'mobile', pelo escopo.yaml gravado na pasta do teste."""
    arq = Path(pasta) / "escopo.yaml"
    if arq.exists():
        dados = yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
        if dados.get("modalidade") in MODALIDADES:
            return dados["modalidade"]
    if (Path(pasta) / "telas.json").exists():
        return "mobile"
    return "api" if (Path(pasta) / "operacoes.json").exists() else "web"


def pasta_da_execucao(url: str) -> Path:
    """Cria pasta de relatório com nome: dominio_YYYYMMDD_HHMMSS"""
    domain = urlparse(url).netloc.replace(".", "_").replace(":", "_")
    if not domain and url:            # Mobile: pasta com o nome do app (mda-2.3.0-27, com.empresa.app)
        nome = str(url).replace("\\", "/")
        nome = Path(nome).stem if nome.lower().endswith(".apk") else nome
        domain = re.sub(r"[^A-Za-z0-9_-]+", "_", nome)[:40]
    domain = domain or "local"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_dir = REPORTS_DIR / f"{domain}_{timestamp}"
    report_dir.mkdir(parents=True, exist_ok=True)
    return report_dir


def planejar(modalidade, inventario: Inventario, escopo: dict, plano_path: Path, usar_ia: bool = True) -> dict:
    """Pede o plano à IA (ou usa o plano padrão), valida e salva plano.json."""
    if not usar_ia:
        plan = modalidade.validar(modalidade.plano_padrao(inventario), inventario, escopo)
        plano_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        return plan

    logger.step(3, "Planejando cenários (etapa 1: IA decide O QUE testar)")
    logger.info(f"Objetivo: {escopo['objetivo'][:100]}")
    logger.info(f"Fluxos no escopo: {len(escopo['fluxos'])}")

    if not adaptador.disponivel():
        logger.warning("GEMINI_API_KEY não configurada. Usando plano padrão (smoke).")
        plan = modalidade.plano_padrao(inventario)
    else:
        logger.info(adaptador.descricao())
        resposta = adaptador.planejar(planejador.montar_pedido(modalidade, inventario, escopo))
        plan = resposta.plano
        # resposta original da IA, antes do validador (para entender um cenário descartado)
        (plano_path.parent / "plano_ia.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2),
                                                         encoding="utf-8")
        if resposta.tokens_entrada or resposta.tokens_saida:
            adaptador.registrar_uso(resposta, plano_path.parent)
            logger.info(f"Tokens: {resposta.tokens_entrada} de entrada, {resposta.tokens_saida} de saída")

    plan = modalidade.validar(plan, inventario, escopo)
    plano_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.success(f"Plano salvo: {plano_path.name} ({len(plan['cenarios'])} cenário(s))")

    for c in plan["cenarios"]:
        logger.info(f"✔ {c['nome']}  [dim]({len(c['passos'])} passos)[/dim]")
    for nc in plan.get("nao_cobertos", []):
        logger.warning(f"Não coberto: {nc['fluxo']} → {nc['motivo']}")
    return plan


def executar(url=None, browser=None, headed=False, no_ai=False, only_scrape=False, no_report=False,
             escopo=None, so_plano=False, saida=None, framework="robot", slowmo=0,
             modalidade="web", escopo_padrao: Path = None):
    """Fluxo completo. Mesmos parâmetros que main.main() sempre aceitou."""
    from modules.reporter import print_summary, open_report
    from nucleo.relatorio import build_report

    browser = browser or DEFAULT_BROWSER
    logger.header("WebTestAI", "Automação inteligente de testes")

    # Sem escopo explícito, usa escopo.yaml da pasta do projeto se existir
    if escopo is None and url is None and escopo_padrao and escopo_padrao.exists():
        escopo = str(escopo_padrao)
    scope = load_scope(escopo, url)
    url = scope["url"]
    mod = MODALIDADES[scope.get("modalidade") or modalidade]      # o escopo diz se é Web, API ou Mobile
    if framework not in mod.frameworks:
        primeiro = next(iter(mod.frameworks))
        logger.warning(f"{framework} não existe para {mod.nome.upper()}: usando {mod.frameworks[primeiro]['nome']}")
        framework = primeiro
    logger.info(f"Escopo: {escopo or 'nenhum (modo smoke)'}")

    if saida:
        report_dir = Path(saida)
        report_dir.mkdir(parents=True, exist_ok=True)
    else:
        report_dir = pasta_da_execucao(url)
    logger.info(f"Pasta de saída: {report_dir}")
    if not (report_dir / "escopo.yaml").exists():      # necessário para trocar de framework depois
        # senha do login vai para o cofre (config/segredos.yaml); aqui fica só a referência
        (report_dir / "escopo.yaml").write_text(
            yaml.safe_dump(proteger_escopo({k: v for k, v in scope.items() if v not in (None, [], "")}),
                           allow_unicode=True, sort_keys=False), encoding="utf-8")

    # ── 1. Mapeamento ─────────────────────────────────────────────────────────
    inventario = mod.mapear(scope, browser, headed)
    mod.salvar_inventario(inventario, report_dir)

    if only_scrape:
        logger.success("Modo --only-scrape: concluído.")
        if mod.nome == "web":
            print_summary(inventario.fonte, report_dir, passed=True)
        return

    # ── 2. Plano (IA) + testes (código) ──────────────────────────────────────
    plan = planejar(mod, inventario, scope, report_dir / "plano.json", usar_ia=not no_ai)
    if not plan["cenarios"]:
        logger.error("Nenhum cenário válido no plano. Revise o escopo.yaml (fluxos/paginas_extras).")
        return
    logger.info(f"Framework: {mod.frameworks[framework]['nome']}")
    test_file = mod.gerar(plan, inventario, scope, framework, report_dir)

    # ── 3. Validação + Execução ───────────────────────────────────────────────
    if not mod.motor.validar(framework, test_file, report_dir):
        logger.error(f"Corrija o problema acima antes de executar (veja {test_file.name}).")
        return

    if so_plano:
        logger.success(f"Modo --so-plano: revise {report_dir / 'plano.json'} e {test_file.name}")
        logger.elapsed()
        return

    passed = mod.motor.executar(PedidoExecucao(framework=framework, arquivo=test_file, pasta=report_dir,
                                               navegador=browser, visivel=headed, pausa_ms=slowmo))
    rel = build_report(report_dir, framework)
    if rel:
        logger.success(f"Relatório: {rel}")

    # ── 4. Relatório ──────────────────────────────────────────────────────────
    if mod.nome == "web":
        print_summary(inventario.fonte, report_dir, passed)
    else:
        logger.success(f"Pasta: {report_dir}") if passed else logger.warning(f"Houve falhas. Pasta: {report_dir}")
    logger.elapsed()

    if not no_report:
        open_report(report_dir)
