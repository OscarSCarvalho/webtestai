"""
Resultados no formato comum, iguais para todas as modalidades e frameworks:
[{nome, passou, tempo, mensagem}]. Lê output.xml (Robot) ou junit.xml (pytest, Cypress).
Movido de modules/executor.py sem mudar o comportamento.
"""
import json
from pathlib import Path


def read_results(output_dir: Path, framework: str) -> list:
    """Resultados num formato único: [{nome, passou, tempo, mensagem}]."""
    out = []
    if framework == "robot":
        xml = output_dir / "output.xml"
        if not xml.exists():
            return out
        from robot.api import ExecutionResult
        for t in ExecutionResult(str(xml)).suite.all_tests:
            out.append({"nome": t.name, "passou": t.passed,
                        "tempo": round(t.elapsed_time.total_seconds(), 1), "mensagem": t.message})
        return out

    xml = output_dir / "junit.xml"
    if not xml.exists():
        return out
    import xml.etree.ElementTree as ET
    names = {}
    plan_file = output_dir / "plano.json"
    if plan_file.exists():   # test_login_valido -> "Login Válido"
        from modalidades.web.geradores.comum import slug
        for c in json.loads(plan_file.read_text(encoding="utf-8")).get("cenarios", []):
            names[f"test_{slug(c['nome'])}"] = c["nome"]
    for tc in ET.parse(xml).getroot().iter("testcase"):
        if tc.find("skipped") is not None:
            continue
        fail = tc.find("failure")
        if fail is None:
            fail = tc.find("error")
        raw = tc.get("name", "")
        nome = names.get(raw, raw.split(" ", 1)[-1] if framework == "cypress" else raw)
        msg = ""
        if fail is not None:
            msg = (fail.get("message") or fail.text or "").strip()
        out.append({"nome": nome, "passou": fail is None,
                    "tempo": round(float(tc.get("time") or 0), 1), "mensagem": msg[:500]})
    return out
