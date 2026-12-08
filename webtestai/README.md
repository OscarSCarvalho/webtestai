# Web Testaí: guia do código

> Documentação de uso: [README da raiz](../README.md). Este arquivo é para quem vai **mexer no código**.

## Arquitetura (Fases 1, 2 e 3)

Um núcleo único e modalidades com o mesmo contrato. Hoje existem **Web** (`modalidades/web/`), **API REST** (`modalidades/api/`) e **Mobile Android** (`modalidades/mobile/`). O escopo diz qual é (`modalidade: api` ou `modalidade: mobile`; sem o campo, é Web) e `nucleo/orquestrador.MODALIDADES` escolhe.

```
escopo → nucleo/orquestrador.executar()
           → modalidade.mapear()            (Web: modalidades/web/mapeador.py)
           → nucleo/orquestrador.planejar()  → ia/adaptador.planejar()  (Gemini ou plano padrão)
           → modalidade.validar()           (Web: modalidades/web/validador.py)
           → modalidade.gerar(framework)    (Web: modalidades/web/geradores/)
           → modalidade.motor.validar() / executar()   (Web: modalidades/web/motor.py)
           → nucleo/resultados.read_results() → nucleo/relatorio.build_report()
```

A IA só **planeja** (`plano.json`), citando elementos pelo `uid`. Todo o resto é código determinístico: seletores, ajustes e a sintaxe de cada framework. Os contratos (`Inventario`, `PedidoIA`, `PedidoExecucao`, `Resultado`, `Modalidade`, `Motor`) estão em `nucleo/contratos.py`.

**Fase 2 (armazenamento):** a interface não roda mais o teste dentro dela. *Rodar* chama `nucleo/fila.enfileirar()`, que grava o pedido no banco (`nucleo/armazenamento.py`, SQLite em `dados/webtestai.db`) e sobe `trabalhador.py` em segundo plano (sem janela no Windows). O trabalhador pega um pedido por vez, grava `execucao.log` enquanto roda, monta o relatório e salva os resultados e os tokens no banco. A tela só lê o status e o log. O status fica no banco: `na_fila`, `rodando`, `concluida`, `falhou`, `cancelada`. Execuções presas em `rodando` (computador desligou) viram `falhou` na próxima vez que a tela abre.

**API (Fase 3):** `modalidades/api/mapeador.py` lê o OpenAPI 3.x ou Swagger 2.0 (arquivo ou URL), resolve os `$ref` e devolve as operações num formato único (`OP1`, `OP2`...) que vai para `operacoes.json`. A IA planeja com as ações de `modalidades/api/catalogo.py` (`requisitar`, `guardar_como`, `autenticar`, `verificar_*`). `validador.py` descarta operação inexistente, variável antes de guardada, cenário sem verificação e, sem `ambiente_de_teste: true`, POST/PUT/PATCH/DELETE. Os geradores escrevem `api.robot` (RequestsLibrary) ou `test_api.py` (httpx), os dois usando `apoio_api.py` (copiado para a pasta do teste) e `contratos.json` (schemas das respostas). Cada modalidade expõe `regenerar()` e `motor.comando()`, que a fila usa sem saber qual é.

**Mobile (Fase 4):** `modalidades/mobile/aparelho.py` monta as capabilities do Appium (UiAutomator2, `noReset: false`: cada sessão começa com o app limpo), acha o SDK por `ANDROID_HOME`, liga o emulador do escopo (`aparelho.avd`) e sobe o Appium local quando ele não está no ar. `tela.py` lê o XML da tela sem aparelho (testável com os XML de `tests/regressao_mobile/telas/`): só elementos visíveis e não encobertos, cada um com um localizador único (accessibility_id > resource-id > texto exato > item de lista > posição, este marcado como frágil). `mapeador.py` explora a partir da tela inicial (`Explorador`: toca primeiro no que combina com o escopo, evita botões perigosos, guarda o caminho de toques até cada tela), segue `caminhos_extras` e faz o login; tudo vai para `telas.json` e os prints para `telas/T*.png`. A IA cita telas (`T3`) e elementos (`M12`); `validador.final_steps()` põe os toques que faltam pelo grafo *elemento → leva_a → tela*. Os geradores escrevem `mobile.robot` (AppiumLibrary) ou `test_mobile.py` (Appium-Python-Client + `apoio_mobile.py`); os dois fecham avisos do sistema e rolam até achar o elemento.

**Segredos:** `nucleo/segredos.py`. Ao gravar o `escopo.yaml` de uma execução, `proteger_escopo()` move a senha do login para `config/segredos.yaml` (fora do Git) e deixa a referência `${SEGREDO:nome}`. `core/scope.load_scope()` resolve a referência só em memória. Os geradores nunca escrevem a senha: leem `WEBTESTAI_LOGIN_SENHA` (Cypress: `CYPRESS_WEBTESTAI_LOGIN_SENHA`), que `motor.env_segredos()` preenche ao rodar. Na API, o token/chave/senha de `autenticacao` vai para o cofre do mesmo jeito e chega aos testes por `WEBTESTAI_API_SEGREDO`. Depois de cada execução, `limpar_saidas()` troca os segredos por `******` no `output.xml`, `junit.xml`, `execucao.log` e `schemathesis.log` e refaz o `log.html`/`report.html` do Robot (o Robot grava o texto digitado e os cabeçalhos enviados). Para vender, só `segredos.py` e `armazenamento.py` mudam (cofre e banco de servidor); a coluna `dono` já existe.

Os arquivos antigos de `modules/` (`scraper`, `ai_generator`, `exporters`, `executor`, `report_html`) ainda existem só como **repasses** para os novos lugares e serão apagados numa fase seguinte. Código novo deve importar dos novos lugares. `modules/reporter.py` continua onde está.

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

A interface (`streamlit run app.py`, na raiz) chama este `main.py` com `--saida` e `--so-plano` para gerar o plano, e põe a execução na fila (`nucleo/fila.py`). O trabalhador roda com `modalidades/web/motor.build_run()` e gera o relatório com `nucleo/relatorio.build_report()`. Para ver erros do trabalhador: `python trabalhador.py`.

## Onde mexer

| Quero... | Arquivo |
|----------|---------|
| Mudar o que é testado | `escopo.yaml` (um por sistema) |
| Mudar a massa de dados padrão | Pela interface (*Massa de dados* → Salvar como padrão, grava `config/massa.yaml`) ou, para a massa de fábrica, `core/scope.py` → `DEFAULT_MASSA` |
| Mudar as regras que a IA segue (Web) | `modalidades/web/catalogo.py` → `SYSTEM_PROMPT` |
| Mudar o que a IA recebe (Web) | `modalidades/web/catalogo.py` → `conteudo_ia()`; de cada elemento: `core/models.py` → `WebElement.for_ai()` |
| Mudar as validações do plano | `modalidades/web/validador.py` → `validate_plan()` |
| Mudar navegação automática / abertura de aba, lista e submenu | `modalidades/web/validador.py` → `_prepare_steps()` e `final_steps()` |
| Criar uma ação nova no plano | `ACOES` em `catalogo.py` + `_step_to_robot()` (`geradores/robot.py`), `_py_step()` (`geradores/playwright.py`) e `_cy_step()` (`geradores/cypress.py`) |
| Mudar o código gerado | `modalidades/web/geradores/robot.py`, `playwright.py` ou `cypress.py` |
| Mudar a ordem de preferência dos seletores | JS: `getCssSelector()` em `modalidades/web/mapeador.py`; Python: `WebElement._locator()` em `core/models.py` |
| Mudar a detecção de elementos | `modalidades/web/mapeador.py` → `_JS_EXTRACT` (`isInteractive`, `getLabel`, `TRIGGER_Q`) |
| Mudar login automático, abas/combos ou iframes | `modalidades/web/mapeador.py` → `_do_login()`, `_expand_hidden()`, `_scrape_frames()` |
| Mudar como cada framework é validado/executado | `modalidades/web/motor.py` → `validate()`, `build_run()` |
| Mudar a leitura de resultados | `nucleo/resultados.py` → `read_results()` |
| Mudar o relatório HTML | `nucleo/relatorio.py` |
| Mudar o fluxo (ordem das etapas) | `nucleo/orquestrador.py` → `executar()` e `planejar()` |
| Trocar ou adicionar provedor de IA | `ia/provedores/<nome>.py` (com `NOME`, `disponivel()`, `descricao()`, `planejar(pedido)`) + registro em `ia/adaptador.py` → `PROVEDORES` |
| Mudar a interface | `../app.py` (tema em `THEMES` / `PALETTE`; telas Testar, Histórico e Ambiente) |
| Mudar o histórico (tabelas, consultas) | `nucleo/armazenamento.py` (único lugar com SQL) |
| Mudar como a fila roda os testes | `nucleo/fila.py` → `rodar()` e `trabalhar()` |
| Mudar onde ficam as senhas | `nucleo/segredos.py` |
| API: ler outro formato de especificação | `modalidades/api/mapeador.py` → `operacoes()` |
| API: regras da IA / ações do plano | `modalidades/api/catalogo.py` → `SYSTEM_PROMPT`, `ACOES` (e o passo em `geradores/robot.py` e `geradores/pytest_api.py`) |
| API: validações do plano | `modalidades/api/validador.py` → `_validar_cenario()` |
| API: verificações nos testes gerados | `modalidades/api/apoio_api.py` (vale para Robot e pytest) |
| API: como roda / Schemathesis | `modalidades/api/motor.py` → `build_run()`, `comando_contrato()` |
| Mobile: capabilities, emulador, Appium | `modalidades/mobile/aparelho.py` → `capabilities()`, `ligar_emulador()`, `garantir_appium()` |
| Mobile: o que vira elemento e qual localizador | `modalidades/mobile/tela.py` → `ler_tela()` |
| Mobile: exploração das telas (limites, botões evitados) | `modalidades/mobile/mapeador.py` → `MAX_TELAS`, `PROFUNDIDADE`, `TEMPO_MAX_S`, `PERIGOSOS`, `Explorador` |
| Mobile: regras da IA / ações do plano | `modalidades/mobile/catalogo.py` → `SYSTEM_PROMPT`, `ACOES` (e o passo em `geradores/robot.py` e `geradores/pytest_mobile.py`) |
| Mobile: validações e navegação automática | `modalidades/mobile/validador.py` → `validate_plan()`, `final_steps()` |
| Mobile: esperas, rolagem e avisos nos testes pytest | `modalidades/mobile/apoio_mobile.py` |
| Trocar modelo, temperatura, esperas, bloqueio de anúncios | `config/.env` (lido em `config/settings.py`) |

## Módulos

| Módulo | Funções principais |
|--------|--------------------|
| `nucleo/contratos.py` | `Alvo`, `Inventario`, `PedidoIA`, `RespostaIA`, `PedidoExecucao`, `Resultado`, `Modalidade`, `Motor` |
| `nucleo/orquestrador.py` | `executar(...)` (fluxo completo; mesmos parâmetros do `main.main()`), `planejar()`, `MODALIDADES` |
| `nucleo/resultados.py` | `read_results(pasta, framework)` → formato comum (Robot: `output.xml`; Playwright/Cypress: `junit.xml`) |
| `nucleo/relatorio.py` | `build_report(pasta, framework)` → `relatorio.html` |
| `ia/adaptador.py` | `planejar(pedido)`, `disponivel()`, `usar(provedor)` (testes), `registrar_uso()` → `uso_ia.json` com os tokens |
| `ia/planejador.py` | `montar_pedido()`, `formato_massa()` (a IA recebe só o formato da massa) |
| `ia/provedores/gemini.py` | Chamada ao Gemini com novas tentativas; `para_dialeto_gemini()` (schema padrão → formato antigo) |
| `modalidades/web/modalidade.py` | `ModalidadeWeb` (implementa o contrato), `MotorWeb`, `inventario_de(result)` |
| `modalidades/web/mapeador.py` | `scrape(url, extra_pages, login)` → `PageScrapeResult` com elementos visíveis, `uid`, `label`, `form_id`, `is_submit`, `abre_com`/`abre_modo`, `frame` |
| `modalidades/web/catalogo.py` | `ACOES`, `SYSTEM_PROMPT`, `PLANO_SCHEMA` (JSON Schema padrão), `conteudo_ia()` |
| `modalidades/web/validador.py` | `validate_plan()`, `default_plan()` (sem IA), `final_steps()`, `used_uids()` |
| `modalidades/web/geradores/` | `build_tests(framework, ...)`, `regenerate(pasta, framework)` (troca de framework sem IA), `FRAMEWORKS`; `robot.py`, `playwright.py`, `cypress.py`, `comum.py` (`slug()`) |
| `modalidades/web/motor.py` | `validate()`, `build_run()`, `execute_any()`, `cypress_installed()` |
| `nucleo/segredos.py` | `proteger_escopo()`, `resolver()`, `guardar()`, `ENV_SENHA_LOGIN`; `WEBTESTAI_COFRE` troca o arquivo |
| `nucleo/armazenamento.py` | Tabelas `projetos`, `escopos`, `execucoes`, `resultados`, `perfis_aparelho` (android/ios); `criar_execucao()`, `pegar_proxima()` (atômico), `concluir()`, `listar()`, `importar_pastas()`; `WEBTESTAI_BANCO` troca o arquivo |
| `nucleo/fila.py` | `enfileirar()`, `garantir_trabalhador()`, `cancelar()`, `recolher_orfas()`, `ler_log()`, `processo_vivo()` (sem dependências, Windows e Linux) |
| `modalidades/api/mapeador.py` | `mapear(fonte, base_url)` → `{titulo, formato, base_url, operacoes}`; `resumo_schema()` (texto curto para a IA) |
| `modalidades/api/catalogo.py` | `ACOES`, `SYSTEM_PROMPT`, `PLANO_SCHEMA`, `conteudo_ia()`, `operacoes_para_ia()` (API grande: só as ligadas aos fluxos) |
| `modalidades/api/validador.py` | `validate_plan()`, `default_plan()` (sem IA: GETs sem parâmetro) |
| `modalidades/api/geradores/` | `build_tests()`, `regenerate()`, `FRAMEWORKS` (`robot`, `pytest`); `comum.py` (`requisicao()`, `nomes_de_teste()`) |
| `modalidades/api/motor.py` | `validate()`, `build_run()`, `execute_any()`, `faltando()`, `rodar_contrato()` (Schemathesis) |
| `modalidades/mobile/aparelho.py` | `perfil()`, `capabilities()`, `caminho_app()`, `aparelhos()`, `avds()`, `ligar_emulador()`, `garantir_appium()`, `pendencias()` |
| `modalidades/mobile/tela.py` | `ler_tela(xml)` → `{assinatura, titulo, elementos}`; `dialogo_do_sistema()` |
| `modalidades/mobile/mapeador.py` | `mapear(escopo)` → `{pacote, telas, elementos, login}` (vai para `telas.json`), `Explorador`, `salvar_prints()` |
| `modalidades/mobile/catalogo.py` | `ACOES`, `SYSTEM_PROMPT`, `PLANO_SCHEMA`, `conteudo_ia()` |
| `modalidades/mobile/validador.py` | `Mapa` (grafo de telas), `validate_plan()`, `final_steps()` |
| `modalidades/mobile/geradores/` | `build_tests()`, `regenerate()`, `FRAMEWORKS` (`robot`, `pytest`); `comum.py` (`plano_pronto()`, `marcas()`) |
| `modalidades/mobile/motor.py` | `preparar()` (Appium e aparelho no ar), `validate()`, `build_run()`, `execute_any()`, `faltando()` |
| `modules/reporter.py` | `save_elements_json()`, `print_summary()`, `open_report()` |
| `core/models.py` | `WebElement` (`best_locator()`, `for_ai()`), `PageScrapeResult` (`by_uid()`, `to_dict()`) |
| `core/scope.py` | `load_scope(path, url)`: escopo + massa de dados (`${LOGIN}`/`${SENHA}` = sempre as credenciais do login). `load_default_massa` / `save_default_massa` / `reset_default_massa` cuidam de `config/massa.yaml`; `massa_key` normaliza o nome do campo |
| `core/logger.py` | Saída colorida e `⏱` tempo de cada etapa (`step()`, `elapsed()`) |

**IA:** `AI_PROVIDER` (padrão `gemini`) escolhe o provedor. `GEMINI_SCHEMA=legado` (padrão) envia o schema no formato antigo, o validado nos sites reais; `GEMINI_SCHEMA=padrao` envia JSON Schema padrão (`responseJsonSchema`). Cada chamada grava `uso_ia.json` na pasta da execução com os tokens gastos.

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
| `tests/unidade/` | Validador do plano, formato da massa enviado à IA, conversão de seletores para Cypress, cofre de senhas (nenhuma senha nos testes gerados), banco e fila |
| `tests/regressao_web/test_geracao.py` | **Fotografias:** 5 cenários (loja com login, cadastro, componentes, iframes, réplica do OrangeHRM) geram exatamente os mesmos `plano.json`, `.robot`, `test_cenarios.py`, `conftest.py` e `.cy.js` guardados em `fotografias/` |
| `tests/regressao_web/test_execucao.py` | Marcado como `lento`: roda os testes gerados de verdade (Robot, Playwright e, se instalado, Cypress) contra os sites locais |
| `tests/regressao_api/` | **API:** Loja API local (`servidor_api.py`, só biblioteca padrão) e o OpenAPI dela; fotografias de `plano.json`, `api.robot`, `test_api.py`, `contratos.json`; execução real em Robot e pytest (inclui criar → consultar → apagar, token do escopo, fila e Schemathesis se instalado) e conferência de que o token não aparece em nenhuma saída |
| `tests/regressao_api/test_zoo.py` + `zoo.py` | **Estresse 1:** zoológico de APIs difíceis (OpenAPI 3 com chave no cabeçalho, corpo aninhado, lista, enum, UUID, envelope, PATCH/409/204; Swagger 2 com Basic e `$ref` circular; API com 200 operações e chave na URL), com planos no formato real do Gemini. Robot e pytest têm que dar o mesmo resultado, e nenhum segredo (nem o Basic codificado) pode sobrar nas saídas |
| `tests/unidade/test_api_mutacoes.py` | **Estresse 2:** 1.500 planos estragados de propósito (semente fixa). O validador nunca trava, o que sobra é coerente e sempre gera Robot e pytest válidos |
| `tests/bateria_api.py` (não roda no pytest) | **Estresse 3:** bateria com o Gemini real em várias APIs, N rodadas, com relatório. Veja o README da raiz, seção 8 |
| `tests/regressao_web/test_fila.py` | Marcado como `lento`: roda a loja (com login) pela fila, como a interface faz, com o trabalhador em outro processo |

Os sites ficam em `tests/regressao_web/sites/` e sobem sozinhos em portas livres. A IA é simulada (`regressao_web/cenarios.py`), então os testes não gastam chamadas nem variam. A massa salva pela interface é ignorada, e o banco e o cofre de senhas são arquivos temporários: a suíte nunca toca no seu histórico.

Se uma fotografia falhar, o teste mostra a diferença. Mudança intencional? Regrave com `python -m pytest tests/regressao_web --atualizar-fotografias` (ou `tests/regressao_api`) e confira o diff no Git antes de commitar.

Depois da suíte, confirme nos sites reais (OrangeHRM, saucedemo, demo.automationtesting.in) com os escopos de `exemplos/`.

## Saídas (`reports/dominio_AAAAMMDD_HHMMSS/`)

API: `escopo.yaml`, `operacoes.json`, `openapi.json`, `plano.json`, `plano_ia.json` (resposta original da IA, antes do validador), `uso_ia.json`, `api.robot` ou `test_api.py`, `apoio_api.py`, `contratos.json`, `relatorio.html`, `execucao.log`, `schemathesis.log` (opcional) e os nativos do Robot.

Web:

`escopo.yaml` (sem a senha), `elements.json`, `plano.json`, `uso_ia.json` (tokens), testes do framework (`scenarios.robot`, `test_cenarios.py` + `conftest.py`, `cenarios.cy.js`), `relatorio.html`, `execucao.log` e, no Robot, `report.html`, `log.html` e `output.xml`.
