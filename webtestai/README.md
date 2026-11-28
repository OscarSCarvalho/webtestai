# WebTestAI — código da ferramenta

> A documentação completa está no [README da raiz](../README.md). Este arquivo é um guia rápido para quem trabalha dentro desta pasta.

## Fluxo

```
escopo.yaml → scraper → IA (plano.json) → validador → .robot → dry-run → Robot Framework
```

A IA só **planeja** os cenários dentro do escopo, citando elementos pelo `uid`. O código valida o plano, escolhe os locators e gera o `.robot`.

## Interface web

Na raiz do repositório: `streamlit run app.py`. Ela só chama o `main.py` daqui com `--saida` e `--so-plano` e depois roda o `.robot` com `executor.build_command()`.

## Rodar a partir desta pasta

```bash
pip install -r requirements.txt
playwright install chromium
rfbrowser init
cp config/.env.example config/.env      # coloque sua GEMINI_API_KEY

python main.py --escopo escopo.yaml --so-plano    # gera e valida, sem executar
python main.py --escopo escopo.yaml --headed      # gera e executa
python main.py https://seusite.com                # sem escopo = só smoke test
```

## Onde mexer

| Quero... | Arquivo |
|----------|---------|
| Mudar o que é testado | `escopo.yaml` (um por sistema) |
| Mudar a massa de dados padrão | `core/scope.py` → `DEFAULT_MASSA` |
| Mudar as regras que a IA segue | `modules/ai_generator.py` → `SYSTEM_PROMPT` |
| Criar uma ação nova no plano | `modules/ai_generator.py` → `ACOES` + `_step_to_robot()`, e em `modules/exporters.py` → `_py_step()` / `_cy_step()` |
| Mudar o código Playwright/Cypress gerado | `modules/exporters.py` |
| Mudar a ordem de preferência dos locators | `core/models.py` → `WebElement.best_locator()` |
| Mudar o que é enviado à IA de cada elemento | `core/models.py` → `WebElement.for_ai()` |
| Mudar a detecção de elementos ou o login automático | `modules/scraper.py` → `_JS_EXTRACT` / `_do_login()` |
| Mudar a validação antes da execução | `modules/executor.py` → `dry_run()` |
| Trocar o modelo do Gemini | `config/.env` → `AI_MODEL` |
| Ajustar temperatura e tokens | `config/.env` / `config/settings.py` |

## Módulos

| Módulo | Funções principais |
|--------|--------------------|
| `modules/scraper.py` | `scrape(url, extra_pages, login)` → `PageScrapeResult` com elementos visíveis, `uid`, `label`, `form_id`, `is_submit` |
| `modules/ai_generator.py` | `generate_plan()` (IA, temperatura 0.2, JSON com schema) → `validate_plan()` → `build_robot()` |
| `modules/exporters.py` | `build_playwright()`, `build_cypress()`, `build_tests(framework, ...)` |
| `modules/executor.py` | `validate()`, `build_run()`, `read_results()` para os 3 frameworks |
| `modules/reporter.py` | `save_elements_json()`, `print_summary()`, `open_report()` |
| `modules/report_html.py` | `build_report(pasta, framework)` → `relatorio.html` (mesmo formato nos 3 frameworks) |
| `core/scope.py` | `load_scope(path, url)` |
| `core/models.py` | `WebElement`, `PageScrapeResult` |

## Saídas (`reports/dominio_AAAAMMDD_HHMMSS/`)

`escopo.yaml`, `elements.json`, `plano.json`, testes do framework, `relatorio.html`, `execucao.log` e, no Robot, `report.html`, `log.html` e `output.xml`
