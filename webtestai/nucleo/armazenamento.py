"""
Armazenamento (Fase 2): histórico de execuções num banco SQLite local (dados/webtestai.db).

Único lugar com SQL. Os arquivos de cada teste (plano, código, logs, prints) continuam nas
pastas de reports/; o banco guarda o índice: o que rodou, quando, em qual framework, o status
na fila, os resultados e os tokens da IA. Para vender (vários usuários), troca-se só este
módulo por um banco de servidor; a coluna "dono" já existe para isso.
"""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

# WEBTESTAI_BANCO troca o arquivo (usado pelos testes da própria ferramenta)
ARQUIVO = Path(os.environ.get("WEBTESTAI_BANCO") or Path(__file__).resolve().parents[1] / "dados" / "webtestai.db")
DONO = "local"
STATUS = ("na_fila", "rodando", "concluida", "falhou", "cancelada")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS projetos (
    id INTEGER PRIMARY KEY, nome TEXT NOT NULL, url TEXT, dono TEXT NOT NULL DEFAULT 'local',
    criado_em TEXT NOT NULL, UNIQUE (dono, nome));
CREATE TABLE IF NOT EXISTS escopos (
    id INTEGER PRIMARY KEY, projeto_id INTEGER NOT NULL REFERENCES projetos(id),
    conteudo TEXT NOT NULL, criado_em TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS execucoes (
    id INTEGER PRIMARY KEY, projeto_id INTEGER REFERENCES projetos(id), escopo_id INTEGER REFERENCES escopos(id),
    pasta TEXT NOT NULL, modalidade TEXT NOT NULL DEFAULT 'web', framework TEXT NOT NULL,
    navegador TEXT, status TEXT NOT NULL, pedido TEXT, pid INTEGER, codigo_saida INTEGER,
    criado_em TEXT NOT NULL, iniciado_em TEXT, terminado_em TEXT,
    total INTEGER DEFAULT 0, passou INTEGER DEFAULT 0, falhou INTEGER DEFAULT 0,
    tokens_entrada INTEGER DEFAULT 0, tokens_saida INTEGER DEFAULT 0, dono TEXT NOT NULL DEFAULT 'local');
CREATE INDEX IF NOT EXISTS ix_execucoes_status ON execucoes(status);
CREATE TABLE IF NOT EXISTS resultados (
    id INTEGER PRIMARY KEY, execucao_id INTEGER NOT NULL REFERENCES execucoes(id) ON DELETE CASCADE,
    nome TEXT NOT NULL, passou INTEGER NOT NULL, tempo REAL, mensagem TEXT);
CREATE TABLE IF NOT EXISTS perfis_aparelho (
    id INTEGER PRIMARY KEY, nome TEXT NOT NULL, plataforma TEXT NOT NULL CHECK (plataforma IN ('android', 'ios')),
    dados TEXT, dono TEXT NOT NULL DEFAULT 'local', UNIQUE (dono, nome));
"""


def agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def conexao():
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ARQUIVO, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")     # a tela lê enquanto o trabalhador grava
    try:
        con.executescript(ESQUEMA)
        yield con
        con.commit()
    finally:
        con.close()


# ── Projetos e escopos ───────────────────────────────────────────────────────

def projeto_da_url(con, url: str) -> int:
    """Um projeto por site (o domínio é o nome). Mobile: o nome do app (mda-2.3.0-27.apk -> mda-2.3.0-27)."""
    from urllib.parse import urlparse
    nome = urlparse(url or "").netloc
    if not nome and url:
        app = str(url).replace("\\", "/").rsplit("/", 1)[-1]
        nome = app[:-4] if app.lower().endswith(".apk") else app
    nome = nome or "local"
    con.execute("INSERT OR IGNORE INTO projetos (nome, url, dono, criado_em) VALUES (?, ?, ?, ?)",
                (nome, url, DONO, agora()))
    return con.execute("SELECT id FROM projetos WHERE dono = ? AND nome = ?", (DONO, nome)).fetchone()["id"]


def _escopo_da_pasta(con, pasta: Path):
    """Guarda o escopo.yaml da pasta (já sem senha: só a referência ao cofre)."""
    arq = Path(pasta) / "escopo.yaml"
    if not arq.exists():
        return None, None
    import yaml
    texto = arq.read_text(encoding="utf-8")
    url = (yaml.safe_load(texto) or {}).get("url", "")
    projeto = projeto_da_url(con, url)
    cur = con.execute("INSERT INTO escopos (projeto_id, conteudo, criado_em) VALUES (?, ?, ?)",
                      (projeto, texto, agora()))
    return projeto, cur.lastrowid


def tokens_da_pasta(pasta: Path) -> tuple:
    arq = Path(pasta) / "uso_ia.json"
    if not arq.exists():
        return 0, 0
    try:
        u = json.loads(arq.read_text(encoding="utf-8"))
        return int(u.get("tokens_entrada") or 0), int(u.get("tokens_saida") or 0)
    except (ValueError, TypeError):
        return 0, 0


# ── Execuções (a fila usa estas funções) ─────────────────────────────────────

def criar_execucao(pasta: Path, framework: str, pedido: dict, navegador: str = "", status: str = "na_fila",
                   modalidade: str = "web") -> int:
    with conexao() as con:
        projeto, escopo = _escopo_da_pasta(con, pasta)
        te, ts = tokens_da_pasta(pasta)
        cur = con.execute(
            "INSERT INTO execucoes (projeto_id, escopo_id, pasta, modalidade, framework, navegador, status, pedido,"
            " criado_em, tokens_entrada, tokens_saida, dono) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (projeto, escopo, str(pasta), modalidade, framework, navegador, status,
             json.dumps(pedido, ensure_ascii=False), agora(), te, ts, DONO))
        return cur.lastrowid


def pegar_proxima(pid: int):
    """Tira o próximo pedido da fila e marca como 'rodando' (atômico: dois trabalhadores nunca pegam o mesmo)."""
    with conexao() as con:
        con.execute("BEGIN IMMEDIATE")
        linha = con.execute("SELECT * FROM execucoes WHERE status = 'na_fila' ORDER BY id LIMIT 1").fetchone()
        if linha is None:
            return None
        con.execute("UPDATE execucoes SET status = 'rodando', pid = ?, iniciado_em = ? WHERE id = ?",
                    (pid, agora(), linha["id"]))
        return dict(linha) | {"status": "rodando", "pid": pid}


def concluir(execucao_id: int, status: str, resultados: list, codigo_saida=None):
    assert status in STATUS
    ok = sum(1 for r in resultados if r["passou"])
    with conexao() as con:
        linha = con.execute("SELECT pasta FROM execucoes WHERE id = ?", (execucao_id,)).fetchone()
        te, ts = tokens_da_pasta(Path(linha["pasta"])) if linha else (0, 0)
        con.execute("DELETE FROM resultados WHERE execucao_id = ?", (execucao_id,))
        con.executemany("INSERT INTO resultados (execucao_id, nome, passou, tempo, mensagem) VALUES (?,?,?,?,?)",
                        [(execucao_id, r["nome"], int(bool(r["passou"])), r.get("tempo"), r.get("mensagem", ""))
                         for r in resultados])
        con.execute("UPDATE execucoes SET status = ?, terminado_em = ?, codigo_saida = ?, total = ?, passou = ?,"
                    " falhou = ?, tokens_entrada = ?, tokens_saida = ? WHERE id = ?",
                    (status, agora(), codigo_saida, len(resultados), ok, len(resultados) - ok, te, ts, execucao_id))


def marcar(execucao_id: int, status: str):
    assert status in STATUS
    with conexao() as con:
        con.execute("UPDATE execucoes SET status = ?, terminado_em = ? WHERE id = ?", (status, agora(), execucao_id))


def obter(execucao_id: int):
    with conexao() as con:
        linha = con.execute("SELECT * FROM execucoes WHERE id = ?", (execucao_id,)).fetchone()
        return dict(linha) if linha else None


def resultados(execucao_id: int) -> list:
    with conexao() as con:
        return [{"nome": r["nome"], "passou": bool(r["passou"]), "tempo": r["tempo"], "mensagem": r["mensagem"]}
                for r in con.execute("SELECT * FROM resultados WHERE execucao_id = ? ORDER BY id", (execucao_id,))]


def listar(limite: int = 200, status: tuple = ()) -> list:
    sql = "SELECT e.*, p.nome AS projeto FROM execucoes e LEFT JOIN projetos p ON p.id = e.projeto_id WHERE e.dono = ?"
    args = [DONO]
    if status:
        sql += f" AND e.status IN ({','.join('?' * len(status))})"
        args += list(status)
    with conexao() as con:
        return [dict(r) for r in con.execute(sql + " ORDER BY e.id DESC LIMIT ?", (*args, limite))]


def apagar_da_pasta(pasta: Path):
    """Quando a pasta do teste é apagada na tela, some do histórico também."""
    with conexao() as con:
        con.execute("DELETE FROM execucoes WHERE pasta = ?", (str(pasta),))


# ── Testes antigos (de antes da Fase 2) ──────────────────────────────────────

def importar_pastas(reports: Path) -> int:
    """Põe no histórico as pastas de reports/ que já têm resultado e ainda não estão no banco."""
    from nucleo.resultados import read_results
    from nucleo.orquestrador import modalidade_da_pasta
    if not Path(reports).exists():
        return 0
    with conexao() as con:
        conhecidas = {r["pasta"] for r in con.execute("SELECT pasta FROM execucoes")}
    novas = 0
    for pasta in sorted(p for p in Path(reports).iterdir() if p.is_dir() and str(p) not in conhecidas):
        modalidade = modalidade_da_pasta(pasta)
        fw = "robot" if (pasta / "output.xml").exists() else None
        if fw is None and (pasta / "junit.xml").exists():
            if modalidade != "web":                      # API e Mobile: o outro framework é o pytest
                fw = "pytest"
            else:
                fw = "cypress" if (pasta / "cenarios.cy.js").exists() and not (pasta / "test_cenarios.py").exists() \
                    else "playwright"
        if fw is None:
            continue
        try:
            res = read_results(pasta, fw)
        except Exception:
            continue
        quando = datetime.fromtimestamp(pasta.stat().st_mtime).isoformat(timespec="seconds")
        eid = criar_execucao(pasta, fw, {"importada": True}, status="concluida", modalidade=modalidade)
        concluir(eid, "concluida", res)
        with conexao() as con:
            con.execute("UPDATE execucoes SET criado_em = ?, iniciado_em = ?, terminado_em = ? WHERE id = ?",
                        (quando, quando, quando, eid))
        novas += 1
    return novas


# ── Perfis de aparelho (Fase 4: Android; iOS só o cadastro) ─────────────────

def salvar_perfil_aparelho(nome: str, plataforma: str, dados: dict) -> int:
    with conexao() as con:
        con.execute("INSERT INTO perfis_aparelho (nome, plataforma, dados, dono) VALUES (?,?,?,?)"
                    " ON CONFLICT (dono, nome) DO UPDATE SET plataforma = excluded.plataforma, dados = excluded.dados",
                    (nome, plataforma, json.dumps(dados, ensure_ascii=False), DONO))
        return con.execute("SELECT id FROM perfis_aparelho WHERE dono = ? AND nome = ?", (DONO, nome)).fetchone()["id"]
