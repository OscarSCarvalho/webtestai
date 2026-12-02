# Web Testaí: guia do código

> Documentação de uso: [README da raiz](../README.md). Este arquivo é para quem vai **mexer no código**.

## Fluxo

```
escopo → scraper.scrape() → ai_generator.generate_plan() → validate_plan() → final_steps()
       → exporters.build_tests(framework) → executor.validate() → executor.build_run() → report_html.build_report()
```

A IA só **planeja** (`plano.json`), citando elementos pelo `uid`. Todo o resto é código determinístico: seletores, ajustes e a sintaxe de cada framework.

## Rodar a partir desta pasta

```bash
pip install -r requirements.txt
playwright install chromium
rfbrowser init
cp config/.env.example config/.env       # coloque sua GEMINI_API_KEY

python main.py --escopo escopo.yaml --so-plano                    # gera e valida, sem executar
python main.py --escopo escopo.yaml --headed --framework playwright
python main.py https://seusite.com                                # sem escopo = smoke test
```

A interface (`streamlit run app.py`, na raiz) chama este `main.py` com `--saida` e `--so-plano`, depois roda os testes com `executor.build_run()` e gera o relatório com `report_html.build_report()`.

## Onde mexer

| Quero... | Arquivo |
|----------|---------|
| Mudar o que é testado | `escopo.yaml` (um por sistema) |
| Mudar a massa de dados padrão | Pela interface (*Massa de dados* → Salvar como padrão, grava `config/massa.yaml`) ou, para a massa de fábrica, `core/scope.py` → `DEFAULT_MASSA` |
| Mudar as regras que a IA segue | `modules/ai_generator.py` → `SYSTEM_PROMPT` |
| Mudar as validações do plano | `modules/ai_generator.py` → `validate_plan()` |
| Mudar navegação automática / abertura de aba, lista e submenu | `modules/ai_generator.py` → `_prepare_steps()` e `final_steps()` |
| Criar uma ação nova no plano | `ACOES` + `_step_to_robot()` em `ai_generator.py`, e `_py_step()` / `_cy_step()` em `exporters.py` |
| Mudar o código Robot gerado | `modules/ai_generator.py` → `build_robot()` |
| Mudar o código Playwright / Cypress gerado | `modules/exporters.py` → `build_playwright()` / `build_cypress()` |
| Mudar a ordem de preferência dos seletores | JS: `getCssSelector()` em `modules/scraper.py`; Python: `WebElement._locator()` em `core/models.py` |
| Mudar o que a IA recebe de cada elemento | `core/models.py` → `WebElement.for_ai()` |
| Mudar a detecção de elementos | `modules/scraper.py` → `_JS_EXTRACT` (`isInteractive`, `getLabel`, `TRIGGER_Q`) |
| Mudar login automático, abas/combos ou iframes | `modules/scraper.py` → `_do_login()`, `_expand_hidden()`, `_scrape_frames()` |
| Mudar como cada framework é validado/executado | `modules/executor.py` → `validate()`, `build_run()`, `read_results()` |
| Mudar o relatório HTML | `modules/report_html.py` |
| Mudar a interface | `../app.py` (tema em `THEMES` / `PALETTE`) |
| Trocar modelo, temperatura, esperas, bloqueio de anúncios | `config/.env` (lido em `config/settings.py`) |

## Módulos

| Módulo | Funções principais |
|--------|--------------------|
| `modules/scraper.py` | `scrape(url, extra_pages, login)` → `PageScrapeResult` com elementos visíveis, `uid`, `label`, `form_id`, `is_submit`, `abre_com`/`abre_modo`, `frame` |
| `modules/ai_generator.py` | `generate_plan()` (Gemini, JSON com schema), `validate_plan()`, `default_plan()` (sem IA), `final_steps()`, `build_robot()` |
| `modules/exporters.py` | `build_playwright()`, `build_cypress()`, `build_tests(framework, ...)`, `regenerate(pasta, framework)` (troca de framework sem IA), `slug()` |
| `modules/executor.py` | `validate()`, `build_run()`, `read_results()` (Robot: `output.xml`; Playwright/Cypress: `junit.xml`), `execute_any()`, `cypress_installed()` |
| `modules/report_html.py` | `build_report(pasta, framework)` → `relatorio.html` |
| `modules/reporter.py` | `save_elements_json()`, `print_summary()`, `open_report()` |
| `core/models.py` | `WebElement` (`best_locator()`, `for_ai()`), `PageScrapeResult` (`by_uid()`, `to_dict()`) |
| `core/scope.py` | `load_scope(path, url)`: escopo + massa de dados (`${LOGIN}`/`${SENHA}` = credenciais do login). `load_default_massa` / `save_default_massa` / `reset_default_massa` cuidam de `config/massa.yaml`; `massa_key` normaliza o nome do campo |
| `core/logger.py` | Saída colorida e `⏱` tempo de cada etapa (`step()`, `elapsed()`) |

## Conceitos importantes

- **`uid`** (`E12`): identificador do elemento no mapeamento. É a única forma de a IA citar um elemento.
- **`abre_com` / `abre_modo`**: o elemento fica escondido até passar o mouse (`hover`) ou clicar (`clique`) no elemento `abre_com`. `final_steps()` insere essa abertura.
- **`frame`**: seletor do iframe onde o elemento está; o seletor final vira `css=#frame >>> seletor` (Robot) e é convertido para `frame_locator` (Playwright) ou `contentDocument` (Cypress).
- **Seletor único (`css_kind="attr"`)**: testado no navegador para achar exatamente 1 elemento; `"path"` é o caminho na árvore (último recurso).

## Testar mudanças

Antes de subir qualquer mudança, rode a suíte da raiz do repositório:

```bash
python -m pytest tests -m "not lento"   # rápidos (~40 s): validador, massa, seletores e fotografias
python -m pytest tests                  # tudo, incluindo a execução real no navegador (~2-3 min)
```

| Pasta | O que garante |
|-------|---------------|
| `tests/unidade/` | Validador do plano, formato da massa enviado à IA, conversão de seletores para Cypress |
| `tests/regressao_web/test_geracao.py` | **Fotografias:** 5 cenários (loja com login, cadastro, componentes, iframes, réplica do OrangeHRM) geram exatamente os mesmos `plano.json`, `.robot`, `test_cenarios.py`, `conftest.py` e `.cy.js` guardados em `fotografias/` |
| `tests/regressao_web/test_execucao.py` | Marcado como `lento`: roda os testes gerados de verdade (Robot, Playwright e, se instalado, Cypress) contra os sites locais |

Os sites ficam em `tests/regressao_web/sites/` e sobem sozinhos em portas livres. A IA é simulada (`regressao_web/cenarios.py`), então os testes não gastam chamadas nem variam, e a massa salva pela interface é ignorada.

Se uma fotografia falhar, o teste mostra a diferença. Mudança intencional? Regrave com `python -m pytest tests/regressao_web --atualizar-fotografias` e confira o diff no Git antes de commitar.

Depois da suíte, confirme nos sites reais (OrangeHRM, saucedemo, demo.automationtesting.in) com os escopos de `exemplos/`.

## Saídas (`reports/dominio_AAAAMMDD_HHMMSS/`)

`escopo.yaml`, `elements.json`, `plano.json`, testes do framework (`scenarios.robot`, `test_cenarios.py` + `conftest.py`, `cenarios.cy.js`), `relatorio.html`, `execucao.log` e, no Robot, `report.html`, `log.html` e `output.xml`.
