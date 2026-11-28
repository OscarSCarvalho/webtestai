# WebTestAI

Ferramenta de automação de testes web com IA, que gera testes em **Robot Framework, Playwright ou Cypress**. Você descreve **o que quer testar** num arquivo de escopo. O WebTestAI abre o sistema no browser, faz login se precisar, mapeia os elementos visíveis de cada página (XPath, CSS, id, name, label, formulário), pede ao **Google Gemini** um **plano de cenários** dentro desse escopo e converte o plano em testes **Robot Framework**, que são validados e executados automaticamente.

> **Princípio:** a IA decide *o que* testar, dentro do escopo. O código decide *como*: locators, keywords e sintaxe. A IA não escreve seletor e não testa nada fora do escopo.

---

## Sumário

- [Como funciona](#como-funciona)
- [Pré-requisitos](#pré-requisitos)
- [Instalação](#instalação)
- [Escopo: a diretriz da IA](#escopo-a-diretriz-da-ia)
- [Interface web](#interface-web)
- [Como usar](#como-usar)
- [O plano de cenários (plano.json)](#o-plano-de-cenários-planojson)
- [Elementos detectados](#elementos-detectados)
- [Estratégia de locators](#estratégia-de-locators)
- [Relatórios gerados](#relatórios-gerados)
- [Configurações (config/.env)](#configurações-configenv)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Modo sem IA](#modo-sem-ia)
- [Solução de problemas](#solução-de-problemas)
- [Tecnologias](#tecnologias)

---

## Como funciona

```
escopo.yaml ─┐
             ▼
[1 Scraper] → [2 IA: plano.json] → [3 Validador] → [4 Gerador .robot] → [5 Dry-run] → [6 Robot Framework] → Relatório
```

| Etapa | Módulo | O que faz |
|-------|--------|-----------|
| 1 | `scraper.py` | Abre o browser com Playwright, faz login automático (se configurado) e mapeia os elementos **visíveis** da página inicial, da página pós-login e das `paginas_extras`. Cada elemento recebe um `uid` (ex: `E12`), label, formulário (`form`) e indica se é o botão de envio |
| 2 | `ai_generator.py` → `generate_plan()` | Envia à IA o **escopo** (objetivo, fluxos, fora do escopo), a massa de dados e os elementos agrupados por página. A IA devolve um **plano em JSON** (formato forçado por schema, temperatura 0.2) |
| 3 | `ai_generator.py` → `validate_plan()` | Descarta cenários que citam elementos inexistentes, usam ações inválidas ou não têm verificação. O que for descartado aparece como **"Não coberto"**, com o motivo |
| 4 | `ai_generator.py` → `build_robot()` | Converte o plano em `.robot` de forma determinística, com locators vindos do scraper e keywords fixas da Browser Library |
| 5 | `executor.py` → `dry_run()` | Roda `robot --dryrun` para validar sintaxe, keywords e variáveis antes de abrir o browser |
| 6 | `executor.py` → `execute()` | Executa os testes com Robot Framework e Browser Library |
| 7 | `reporter.py` | Mostra o resumo e abre o `report.html` |

### Por que em duas etapas?

Na versão anterior, a IA recebia só a URL, uma foto da página inicial e a ordem "gere no mínimo 5 cenários". Sem diretriz, ela inventava fluxos e seletores e fazia testes aleatórios. Agora:

| Antes | Agora |
|-------|-------|
| Só a URL, sem objetivo | `escopo.yaml` com objetivo, fluxos e o que fica fora |
| "Gere no mínimo 5 cenários" | Cada fluxo do escopo vira pelo menos 1 cenário, até `max_cenarios` |
| Temperatura padrão (alta) | Temperatura 0.2: mesmo site, mesmo plano |
| Só a primeira tela | Login automático + várias páginas |
| Elementos invisíveis incluídos | Só elementos visíveis |
| Campos soltos, sem formulário | Campos com `label`, `form` e botão `submit` |
| A IA escrevia o `.robot` e os locators | A IA escreve um plano. O código gera o `.robot` |
| Nenhuma validação | Validação do plano + `robot --dryrun` |

---

## Pré-requisitos

- Python 3.10 ou superior
- Node.js (necessário para o `rfbrowser init`)
- API key gratuita do Google Gemini (opcional: sem ela, roda o modo smoke sem IA)

---

## Instalação

### 1. Clonar o repositório

```bash
git clone https://github.com/OscarSCarvalho/webtestai.git
cd webtestai
```

### 2. Criar e ativar o ambiente virtual

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 3. Instalar as dependências Python

```bash
pip install -r webtestai/requirements.txt
```

### 4. Instalar os browsers

```bash
playwright install chromium     # usado pelo scraper
rfbrowser init                  # usado pelo Robot Framework (Browser Library)
```

### 5. Configurar a API key do Gemini

Crie uma API key gratuita em [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey). Depois copie `webtestai/config/.env.example` para `webtestai/config/.env` e preencha:

```env
GEMINI_API_KEY=AIzaSy...sua_chave_aqui
AI_MODEL=gemini-3.5-flash
DEFAULT_BROWSER=chromium
HEADLESS=true
PAGE_TIMEOUT=30
MAX_ELEMENTS_PER_TYPE=40
AI_TEMPERATURE=0.2
```

---

## Escopo: a diretriz da IA

O arquivo `webtestai/escopo.yaml` diz à IA **o que testar**. Sem escopo, a ferramenta faz apenas um smoke test (carregamento + menu principal) e não inventa fluxos de negócio.

Crie um arquivo por sistema, por exemplo `escopo_saucedemo.yaml` ou `escopo_erp.yaml`:

```yaml
url: https://www.saucedemo.com

objetivo: >
  Loja virtual. Validar login, adição de produto ao carrinho e início do checkout.

fluxos:
  - Login com usuário e senha válidos deve abrir a lista de produtos
  - Login com senha errada deve mostrar mensagem de erro
  - Adicionar um produto ao carrinho e conferir que o contador mostra 1

fora_do_escopo:
  - Links de redes sociais
  - Rodapé

login:
  usuario: standard_user
  senha: secret_sauce

paginas_extras:
  - https://www.saucedemo.com/cart.html

max_cenarios: 8

massa_de_dados:
  nome: Oscar
  email: teste@athostecnologia.com.br
  cpf: 137.208.120-81
```

### Campos do escopo

| Campo | Obrigatório | Descrição |
|-------|-------------|-----------|
| `url` | sim* | Página inicial. *A URL passada na linha de comando tem prioridade |
| `objetivo` | recomendado | O que o sistema faz e o que deve ser validado (1 a 3 frases) |
| `fluxos` | recomendado | Um fluxo por linha, em português. Cada um vira pelo menos 1 cenário |
| `fora_do_escopo` | não | O que a IA não deve testar |
| `login.usuario` / `login.senha` | não | Ativa o login automático antes de mapear as páginas internas |
| `login.url` | não | Página de login, se for diferente da `url` |
| `login.usuario_campo` / `senha_campo` / `botao_entrar` | não | Seletores (formato Playwright, ex: `#user-name`), só se a detecção automática falhar |
| `paginas_extras` | não | Outras páginas para mapear (acessadas depois do login) |
| `max_cenarios` | não | Limite de cenários (padrão: 8) |
| `massa_de_dados` | não | Dados para formulários. Com `login` no escopo, `${LOGIN}` e `${SENHA}` passam a ser o usuário e a senha do login (a não ser que você defina `login`/`senha` aqui). Viram `${NOME}`, `${EMAIL}` etc. no `.robot`. Valores omitidos usam o padrão do `core/scope.py` |

### Dicas para escrever bons fluxos

- Escreva o **resultado esperado**: "Login com senha errada **deve mostrar mensagem de erro**".
- Se você souber a mensagem exata, inclua no fluxo: "deve mostrar *Usuário ou senha inválidos*". A IA usa esse texto na verificação.
- Se aparecer **"Não coberto: tela X não foi mapeada"**, adicione a URL dessa tela em `paginas_extras`.

---

## Interface web

A forma mais prática de usar o Web Testaí. Na raiz do repositório:

```bash
streamlit run app.py
```

Abre no navegador (http://localhost:8501), com tema claro ou escuro, e mostra o progresso em 4 passos:

| Passo | O que você faz |
|-------|----------------|
| **1. Escopo** | Preenche a URL, o objetivo, os fluxos (um por linha) e, se houver, o usuário e a senha de login. Em *Mais opções*: outras páginas e o que fica fora do escopo |
| **2. Plano** | Vê os cenários que a IA criou, marca quais vai rodar, confere os passos e o código gerado. Fluxos que a IA não conseguiu cobrir aparecem em amarelo, com o motivo |
| **3. Execução** | Um clique. O log aparece ao vivo |
| **4. Resultado** | Cenários que passaram e falharam, porcentagem de sucesso, mensagem de erro e prints das falhas |

### Botões

| Botão | Onde | O que faz |
|-------|------|-----------|
| **Novo teste** | cabeçalho | Limpa o formulário e o plano (os testes já gerados continuam em `webtestai/reports/`) |
| **Escuro / Claro** | cabeçalho | Alterna o tema |
| **Salvar testes** | passo 2 | Baixa um `.zip` com o plano, os testes em cada framework gerado, os relatórios e o escopo (sem a senha) |
| **Apagar testes** | passo 2 | *Apagar este teste* (só a pasta atual) ou *Apagar todos os testes gerados* (limpa `webtestai/reports/`) |

### Frameworks

Escolha na barra lateral, em **Gerar testes em**:

| Framework | Arquivo gerado | Roda pela interface |
|-----------|----------------|---------------------|
| **Robot Framework** | `scenarios.robot` (Browser Library) | Sim |
| **Playwright** | `test_cenarios.py` + `conftest.py` (Python + pytest) | Sim |
| **Cypress** | `cenarios.cy.js` | Sim, depois de instalar o Cypress uma vez (abaixo) |

O plano da IA não depende de framework: **trocar o framework depois de gerar o plano não chama a IA de novo**, só gera o código no outro formato.

**Instalar o Cypress (uma vez, precisa do Node.js):**
```bash
cd webtestai/cypress_runner
npm install
```
Depois reinicie a interface. Sem isso, o arquivo Cypress continua sendo gerado e pode ser baixado.

Na barra lateral também ficam: chave do Gemini (se não estiver no `.env`), ligar/desligar a IA, navegador, mostrar o navegador ao rodar, máximo de cenários e **carregar um escopo salvo** (`.yaml`), que preenche o formulário inteiro.

> A interface só chama a mesma ferramenta da linha de comando (`webtestai/main.py`). Tudo o que ela gera fica em `webtestai/reports/`.

---

## Como usar

### Modo interativo no terminal

Na raiz do repositório:

```bash
python run_interactive.py
```

O runner pergunta o arquivo de escopo (Enter usa o `webtestai/escopo.yaml`; `-` roda sem escopo e pede a URL), o modo e o browser:

```
[1] Testes completos com IA  + browser visível   (recomendado)
[2] Testes completos com IA  + headless (sem UI)
[3] Testes sem IA (template padrão) + browser visível
[4] Apenas capturar elementos da página
[5] Só gerar o plano e o .robot (revisar antes de rodar)
```

### Linha de comando

```bash
# Gera o plano e o .robot, valida com dry-run e NÃO executa (revise o plano.json)
python main.py --escopo webtestai/escopo.yaml --so-plano

# Gera e executa com o browser visível
python main.py --escopo webtestai/escopo.yaml --headed

# Sem argumentos: usa webtestai/escopo.yaml se o arquivo existir
python main.py

# Só a URL, sem escopo: faz apenas smoke test
python main.py https://seusite.com

# Só mapear os elementos (gera elements.json)
python main.py --escopo webtestai/escopo.yaml --only-scrape

# Sem IA (não precisa de API key)
python main.py --escopo webtestai/escopo.yaml --no-ai

# Outro browser / sem abrir o relatório no final
python main.py --escopo webtestai/escopo.yaml --browser firefox --no-report
```

| Opção | Descrição |
|-------|-----------|
| `url` | URL do sistema (opcional se estiver no escopo) |
| `--escopo ARQUIVO` | Arquivo YAML de escopo |
| `--so-plano` | Gera `plano.json` e `scenarios.robot`, valida e para |
| `--headed` | Mostra o browser |
| `--only-scrape` | Só captura os elementos |
| `--no-ai` | Usa o plano padrão (smoke) sem chamar a IA |
| `--browser` | `chromium`, `firefox` ou `webkit` |
| `--no-report` | Não abre o `report.html` no final |
| `--saida PASTA` | Grava os arquivos nessa pasta (usado pela interface web) |
| `--framework` | `robot` (padrão), `playwright` ou `cypress` |

> `python main.py` na raiz encaminha para `webtestai/main.py`. Os dois aceitam as mesmas opções.

---

## O plano de cenários (plano.json)

A IA devolve um plano neste formato:

```json
{
  "cenarios": [
    {
      "nome": "Login Invalido Mostra Erro",
      "fluxo": "Login com senha errada deve mostrar mensagem de erro",
      "tags": ["negativo"],
      "passos": [
        { "acao": "preencher", "elemento": "E1", "valor": "standard_user" },
        { "acao": "preencher", "elemento": "E2", "valor": "senha_errada" },
        { "acao": "clicar",    "elemento": "E3" },
        { "acao": "verificar_texto", "valor": "do not match" }
      ]
    }
  ],
  "nao_cobertos": [
    { "fluxo": "Finalizar pagamento", "motivo": "tela de pagamento não foi mapeada" }
  ]
}
```

Você pode **editar o `plano.json`** e regenerar o `.robot`, ou ajustar o escopo e rodar de novo.

### Ações permitidas

| Ação | Usa | Vira no Robot |
|------|-----|---------------|
| `abrir` | valor (URL ou caminho) | `Go To` + `Wait For Load State` |
| `login` | — | keyword `Fazer Login` (do escopo) |
| `clicar` | elemento | `Aguardar E Clicar` |
| `preencher` | elemento + valor | `Preencher Campo` |
| `selecionar` | elemento + valor | `Select Options By ... label` |
| `marcar` / `desmarcar` | elemento | `Check Checkbox` / `Uncheck Checkbox` |
| `pressionar` | valor (tecla) | `Keyboard Key press` |
| `passar_mouse` | elemento | `Hover` |
| `abrir_nova_aba` | elemento | `Abrir E Validar Nova Aba` |
| `aceitar_alerta` | valor opcional (texto do prompt) — **antes** do clique que abre o alerta | `Handle Future Dialogs action=accept prompt_input=...` |
| `cancelar_alerta` | — **antes** do clique que abre o alerta/confirm | `Handle Future Dialogs action=dismiss` |
| `verificar_visivel` | elemento | `Wait For Elements State ... visible` |
| `verificar_texto` | valor | `Get Text css=body *= valor` |
| `verificar_valor` | elemento + valor (vazio = campo limpo) | `Get Text ... == valor` (em `<select>`: `Get Selected Options ... label == valor`) |
| `verificar_marcado` / `verificar_desmarcado` | elemento | `Get Checkbox State ... == checked/unchecked` |
| `verificar_url` | valor | `Get Url *= valor` |
| `verificar_titulo` | valor | `Get Title *= valor` |

### Ajustes automáticos antes de gerar o `.robot`

- **Navegação automática:** se um passo usa um elemento de outra página e a ferramenta sabe em que página o teste está (início, depois de `abrir`, depois de `login` ou depois de clicar num link com `href`), ela insere `Go To` para a página certa. Depois de clicar num botão, a página atual fica "desconhecida" e nada é inserido.
- **`selecionar` em combo customizado:** se a IA usar `selecionar` num campo que não é `<select>`, vira clique na opção com aquele texto (a opção mapeada, ou `text="..."` visível).
- **Aspas:** valores copiados com aspas do fluxo são limpos.

### Regras do validador

Um cenário é **descartado** (e listado em "Não coberto") quando:
- cita um `uid` que não foi mapeado;
- usa uma ação fora da lista;
- tem uma ação que exige valor, mas sem valor;
- usa `login` sem login configurado no escopo;
- não tem nenhuma verificação (`verificar_*` ou `abrir_nova_aba`, que já confere a aba nova).

---

## Elementos detectados

O scraper executa JavaScript na página renderizada (`page.evaluate()`) e captura apenas elementos **visíveis**. Cópias escondidas, como o menu mobile, são descartadas antes da deduplicação.

### Por tag e comportamento

| Critério | Tipo resultante |
|----------|-----------------|
| `<a>`, `role="link"` | link |
| `<button>`, `role="button"` | button |
| `<input>`, `<select>`, `<textarea>` | input / select / textarea |
| `role="tab"` / `"checkbox"` / `"radio"` / `"switch"` | tab / checkbox / radio / switch |
| `role="menuitem"` ou dentro de menu | menu_item |
| Dentro de `<nav>` / `<header>` | nav_item |
| `onclick`, `ng-click`, `@click`, `tabindex>=0`, `cursor:pointer` + texto | interactive |

`<label>` ligado a um campo não vira elemento próprio: o texto dele vai no campo `label`.

### O que a IA recebe de cada elemento

```json
{ "uid": "E2", "tipo": "password", "label": "Senha", "name": "pass",
  "form": "P1F1", "submit": true, "area": "menu", "nova_aba": true, "opcoes": ["SP", "RJ"] }
```

Campos vazios são omitidos para economizar tokens. O `elements.json` guarda o registro completo (xpath, css, id, data-testid, visibilidade etc.).

### Prioridade

| Prioridade | Elementos |
|-----------|-----------|
| high | campos e botões, tudo que está dentro de formulário |
| medium | navegação, menus e links de conteúdo |
| low | rodapé e demais elementos clicáveis |

Itens de navbar e rodapé que se repetem em várias páginas são enviados uma vez só.

---

## Estratégia de locators

O scraper testa candidatos **dentro do navegador** e fica com o primeiro seletor que encontra **exatamente 1 elemento** na página:

```
1. id                     → #login-button
2. data-testid / data-cy  → [data-testid="add-to-cart"]
3. name + value (rádio)   → input[name="radiooptions"][value="Male"]
4. name                   → input[name="email"]
5. placeholder            → input[placeholder="First Name"]
6. ng-model / formcontrolname / v-model → input[ng-model="Phone"]
7. aria-label / title / alt
8. type (se único)        → input[type="email"]
9. href (links)           → a[href="WebTable.html"]
10. classes               → button.btn.btn-primary
11. caminho na árvore     → form > div:nth-of-type(3) > input   (último recurso)
```

No `.robot` vira `id=...`, `css=...` ou, para links e botões sem atributo único, `role=link[name="..."]`.

O rótulo de cada campo é descoberto mesmo quando o site não liga o `<label>` ao `<input>` (comum em Angular/Bootstrap): o scraper procura o rótulo ao lado (checkbox/rádio) e no grupo do formulário (`.form-group`). Rótulos não viram elementos próprios, para a IA não tentar digitar neles.

### Conteúdo escondido e iframes

| Situação | Como o scraper mapeia | No `.robot` |
|----------|----------------------|-------------|
| Submenu que abre passando o mouse (*SwitchTo → Windows*) | item com `abre_com` = menu, modo `hover` | `Hover` no menu antes do clique |
| Abas (`role=tab`, `data-toggle=tab`) | clica em cada aba e captura o que aparece; `abre_com` = aba, modo `clique` | clica na aba antes |
| Combos customizados (select2, `role=combobox`) e listas de seleção múltipla | clica no campo e captura as opções que aparecem | clica no campo antes de clicar na opção |
| `<select>` comum | todas as opções (até 200) vão para a IA | `Select Options By ... label` |
| Iframes visíveis (até 5, inclusive iframe dentro de iframe) | elementos com `frame` = seletor do iframe | `css=#frame >>> seletor` |
| Alertas do navegador (alert/confirm/prompt) | não são elementos da página | ações `aceitar_alerta` / `cancelar_alerta` |

Links sem `href` e itens de lista sem atributo único usam o **texto** como seletor (`xpath=(//li[normalize-space()="India"])[1]`), que resiste a mudança de ordem.

**Submenus escondidos** (ex: *SwitchTo → Windows*, que só aparece passando o mouse) também são mapeados, com o campo `abre_com` apontando para o item que abre o menu. A IA só precisa mandar `clicar` no item: o `.robot` faz `Hover` no menu automaticamente antes do clique.

---

## Relatórios gerados

Cada execução cria uma pasta em `webtestai/reports/` com o nome `dominio_AAAAMMDD_HHMMSS`:

```
reports/www_saucedemo_com_20261128_131500/
├── escopo.yaml        ← o que foi pedido (usado para trocar de framework)
├── elements.json      ← elementos mapeados de todas as páginas (com uid)
├── plano.json         ← o que a IA decidiu testar + fluxos não cobertos
├── scenarios.robot    ← testes Robot Framework        ┐
├── test_cenarios.py   ← testes Playwright (+ conftest) ├ conforme o(s) framework(s) gerado(s)
├── cenarios.cy.js     ← testes Cypress                ┘
├── relatorio.html     ← RELATÓRIO DO WEB TESTAÍ (todos os frameworks)
├── execucao.log       ← tudo o que apareceu no terminal durante a execução
├── report.html        ← relatório nativo do Robot (só Robot)
└── log.html           ← log passo a passo do Robot (só Robot)
```

### relatorio.html

O mesmo formato para Robot, Playwright e Cypress, num único arquivo que abre em qualquer navegador e pode ser enviado por e-mail:

- placar: cenários, passaram, falharam e % de sucesso;
- cada cenário com status, tempo, fluxo do escopo e passos em português ("preencher \"Usuário\" → oscar");
- falhas primeiro e já abertas, com a mensagem de erro e o **print da tela embutido**;
- fluxos que o plano não cobriu.

Na interface, os botões **Relatório** e **Log da execução** aparecem no resultado de qualquer framework; no Robot aparecem também **Relatório Robot** e **Log Robot**.

---

## Configurações (config/.env)

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `GEMINI_API_KEY` | — | API key do Gemini. Sem ela, usa o plano padrão (smoke) |
| `AI_MODEL` | `gemini-3.5-flash` | Modelo do Gemini. Se o Google desligar o modelo (erro 404), troque aqui |
| `AI_TEMPERATURE` | `0.2` | Criatividade da IA. Baixa = previsível. Não suba acima de 0.5 |
| `DEFAULT_BROWSER` | `chromium` | `chromium`, `firefox` ou `webkit` |
| `BROWSER_CHANNEL` | — | Canal do browser (ex: `chrome`, `msedge`) |
| `HEADLESS` | `true` | `true` = sem janela |
| `PAGE_TIMEOUT` | `30` | Segundos para carregar cada página no mapeamento |
| `MAX_ELEMENTS_PER_TYPE` | `40` | Máximo de elementos por tipo, por página |
| `SCRAPE_IDLE_WAIT` | `3` | Segundos esperando a página "acalmar" no mapeamento. Aumente se vierem poucos elementos |
| `BLOQUEAR_ANUNCIOS` | `true` | Bloqueia domínios de anúncio (Google Ads, DoubleClick, Taboola...) no mapeamento e na execução (Chromium) |

O limite de tokens (`AI_MAX_TOKENS`) fica em `config/settings.py`.

> **Privacidade:** no plano gratuito da API, o Google pode usar os dados enviados para melhorar os produtos dele. A IA recebe textos, labels e URLs das telas. Para sistemas internos ou de clientes, use o plano pago do Gemini ou o modo `--no-ai`.

---

## Estrutura do repositório

```
webtestai/                       ← raiz do repositório
├── README.md                    ← esta documentação
├── app.py                       ← interface web (streamlit run app.py)
├── .streamlit/config.toml       ← tema e opções da interface
├── main.py                      ← atalho para webtestai/main.py
├── run_interactive.py           ← menu interativo no terminal
│
└── webtestai/                   ← código da ferramenta
    ├── main.py                  ← ponto de entrada CLI (orquestra as etapas)
    ├── escopo.yaml              ← escopo de exemplo (a diretriz da IA)
    ├── requirements.txt
    │
    ├── config/
    │   ├── settings.py          ← carrega o .env
    │   ├── .env.example         ← modelo de configuração
    │   └── .env                 ← sua configuração (não commitar)
    │
    ├── core/
    │   ├── models.py            ← WebElement (best_locator, for_ai) e PageScrapeResult
    │   ├── scope.py             ← leitura do escopo.yaml + massa de dados padrão
    │   └── logger.py            ← saída colorida (Rich)
    │
    ├── modules/
    │   ├── scraper.py           ← login automático + mapeamento multi-página
    │   ├── ai_generator.py      ← plano (IA) → validação → .robot (código)
    │   ├── exporters.py         ← mesmo plano → Playwright (pytest) e Cypress
    │   ├── executor.py          ← dry-run + execução Robot Framework
    │   └── reporter.py          ← JSON de elementos, resumo e relatório
    │
    ├── cypress_runner/          ← pasta para rodar Cypress (npm install uma vez)
    └── reports/                 ← saídas (ignorado pelo git)
```

---

## Modo sem IA

```bash
python main.py --escopo webtestai/escopo.yaml --no-ai
```

Também é usado automaticamente quando não há `GEMINI_API_KEY`. Gera um plano padrão com:
- verificação do título e dos principais campos e botões visíveis da página inicial;
- até 3 cenários de navegação pelo menu principal.

O resultado passa pelo mesmo validador, gerador e dry-run do modo com IA.

---

## Solução de problemas

### "Não coberto: ... não foi mapeada"
A IA não achou os elementos necessários. Adicione a URL da tela em `paginas_extras` ou confira se o login funcionou.

### "Login automático falhou"
A detecção não encontrou os campos. Informe no escopo:
```yaml
login:
  usuario: meu.usuario
  senha: minhaSenha
  usuario_campo: "#username"
  senha_campo: "#password"
  botao_entrar: "button[type=submit]"
```

### "Cenário descartado: elemento 'E99' não foi mapeado"
A IA citou um elemento que não existe. Isso é esperado: o validador barrou o cenário. Se acontecer com frequência, deixe os fluxos do escopo mais específicos.

### "Dry-run encontrou erros no .robot gerado"
O `.robot` tem erro de sintaxe ou keyword. O erro aparece no terminal e o arquivo fica na pasta do relatório. Abra uma issue com o `plano.json`.

### URL termina com `#google_vignette`
Um anúncio de tela cheia do Google cobriu a página. Confira se `BLOQUEAR_ANUNCIOS=true` e se o navegador é `chromium` (o bloqueio na execução usa um recurso do Chromium).

### `Element is not an <input>` ou `Not a checkbox`
O teste tentou digitar ou marcar algo que não é campo. Desde a versão com seletor único isso não deve ocorrer; se ocorrer, rode `--only-scrape`, abra o `elements.json` e veja o `css_selector` do elemento.

### Teste falha em `verificar_texto`
A mensagem real é diferente da que a IA supôs. Escreva o texto exato no fluxo do escopo ou edite o `plano.json`.

### Testes falhando com "strict mode violation"
Raro, porque os locators já usam `>> nth=0`. Se acontecer, edite a variável `${E..}` no `scenarios.robot`.

### Poucos elementos capturados
Rode `--only-scrape` e abra o `elements.json`. Se o site demora para carregar, aumente `PAGE_TIMEOUT`. Use `--headed` para ver se há captcha ou bloqueio anti-bot.

### `UnicodeEncodeError` no Windows
```bash
set PYTHONIOENCODING=utf-8
```

### Erro 404 ao chamar o Gemini
O modelo foi desligado pelo Google. Troque `AI_MODEL` no `config/.env` por um modelo atual (lista em [ai.google.dev/gemini-api/docs/models](https://ai.google.dev/gemini-api/docs/models)).

### Erro 429 ao chamar o Gemini
Limite do plano gratuito atingido. A ferramenta tenta de novo sozinha algumas vezes. Se continuar, espere alguns minutos ou veja seus limites no Google AI Studio.

### `Executable doesn't exist ... chrome-headless-shell`
O browser do Robot Framework não foi instalado. Rode `rfbrowser init`.

---

## Tecnologias

| Tecnologia | Versão | Uso |
|-----------|--------|-----|
| Python | 3.10+ | Linguagem principal |
| Playwright | 1.44+ | Login, renderização e mapeamento de elementos |
| BeautifulSoup4 | 4.12+ | Fallback de parsing HTML |
| PyYAML | 6.0+ | Leitura do escopo |
| Robot Framework | 7.0+ | Execução dos testes |
| Browser Library | 18.0+ | Keywords Playwright no Robot Framework |
| Google Gemini Flash (3.5 por padrão) | — | Planejamento dos cenários (REST API, JSON com schema) |
| Rich | 13.7+ | Saída colorida no terminal |
| Streamlit | 1.40+ | Interface web |
| pytest | 8.0+ | Execução dos testes Playwright gerados |
| Cypress | 13+ (opcional) | Execução dos testes Cypress gerados |

---

## Licença

MIT
