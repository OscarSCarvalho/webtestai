# 🤖 Web Testaí

**Automação de testes com IA, para sites, APIs REST e apps Android.** Você descreve em português o que quer testar. Num site, o Web Testaí abre o sistema no navegador, mapeia os elementos de cada tela, pede ao Google Gemini um plano de cenários dentro do que você pediu e gera os testes prontos em **Robot Framework**, **Playwright** ou **Cypress**. Numa API, ele lê o OpenAPI (Swagger) e gera os testes em **Robot Framework** ou **pytest** ([seção 8](#8-testes-de-api-rest)). Num app Android, ele abre o app no emulador ou no celular pelo Appium, explora as telas e gera os testes em **Robot Framework** ou **pytest** ([seção 9](#9-testes-de-app-android-mobile)). Depois roda, mostra o resultado e gera um relatório.

![Interface do Web Testaí: formulário do escopo](docs/img/interface-escopo.png)

> **Princípio:** a IA decide **o que** testar, dentro do escopo que você escreveu. O código decide **como**: seletores, comandos e sintaxe de cada framework. A IA não inventa seletor e não testa nada fora do escopo.

---

## Sumário

1. [O que a ferramenta faz](#1-o-que-a-ferramenta-faz)
2. [Início rápido](#2-início-rápido)
3. [Instalação completa](#3-instalação-completa)
4. [Usando a interface web](#4-usando-a-interface-web)
5. [Escrevendo o escopo](#5-escrevendo-o-escopo)
6. [Linha de comando](#6-linha-de-comando)
7. [Frameworks gerados](#7-frameworks-gerados)
8. [Testes de API REST](#8-testes-de-api-rest)
9. [Testes de app Android (Mobile)](#9-testes-de-app-android-mobile)
10. [Saídas e relatório](#10-saídas-e-relatório)
11. [Como funciona por dentro](#11-como-funciona-por-dentro)
12. [Mapeamento de elementos](#12-mapeamento-de-elementos)
13. [Configurações (`.env`)](#13-configurações-env)
14. [Estrutura do repositório](#14-estrutura-do-repositório)
15. [Solução de problemas](#15-solução-de-problemas)
16. [Sites validados](#16-sites-validados)
17. [Limitações conhecidas](#17-limitações-conhecidas)
18. [Histórico de evolução](#18-histórico-de-evolução)
19. [Tecnologias](#19-tecnologias)

---

## 1. O que a ferramenta faz

| Você faz | A ferramenta faz |
|----------|------------------|
| Informa a URL, o objetivo e os fluxos que quer testar (um por linha) | Abre o site, faz login se precisar e mapeia os elementos de cada página |
| Revisa o plano de cenários | A IA cria os cenários, citando só elementos que existem; o validador descarta o que for inventado |
| Escolhe o framework | Gera o código em Robot Framework, Playwright ou Cypress, a partir do mesmo plano |
| Clica em **Rodar** | Executa, mostra quem passou e quem falhou, com prints das falhas e relatório HTML |

**Destaques:**
- **Escopo como diretriz:** sem fluxos, a IA faz só um smoke test, sem inventar regra de negócio.
- **Três frameworks, um plano:** trocar de framework não chama a IA de novo.
- **Mapeamento robusto:** seletor único testado no navegador, rótulos ligados aos campos, submenus, abas, combos customizados (select2, multiselect), iframes e alertas.
- **Anúncios bloqueados** no mapeamento e na execução.
- **Relatório próprio** (`relatorio.html`) no mesmo formato para os três frameworks.
- **Testes de API REST** a partir do OpenAPI 3.x ou Swagger 2.0, com encadeamento de chamadas (criar → consultar → apagar) e trava para não alterar dados fora de um ambiente de teste.
- **Testes de app Android** pelo Appium (emulador ou celular): exploração das telas com print de cada uma, login, telas que dependem de estado e navegação entre telas posta pelo código.
- **Interface web** com tema claro e escuro, histórico de execuções e testes rodando em segundo plano.

---

## 2. Início rápido

```bash
git clone https://github.com/OscarSCarvalho/webtestai.git
cd webtestai
python -m venv .venv
source .venv/bin/activate              # Windows (PowerShell): .venv\Scripts\activate
pip install -r webtestai/requirements.txt
playwright install chromium
rfbrowser init
cp webtestai/config/.env.example webtestai/config/.env   # coloque sua GEMINI_API_KEY
streamlit run app.py
```

Abre em **http://localhost:8501**. Para um primeiro teste, carregue um escopo pronto da pasta [`exemplos/`](exemplos/) na barra lateral (*Escopo salvo*), por exemplo `exemplos/saucedemo.yaml`, e clique em **Gerar plano**.

---

## 3. Instalação completa

### Pré-requisitos

| Item | Para quê |
|------|----------|
| Python 3.10+ | A ferramenta |
| Node.js (LTS) | `rfbrowser init` (Robot Framework) e Cypress |
| Chave do Google Gemini (gratuita) | Planejamento com IA. Sem chave, a ferramenta faz só um smoke test |
| Android SDK + Appium (opcional) | Só para testar apps Android ([seção 9](#9-testes-de-app-android-mobile)) |

### Passo a passo

**1. Clonar e criar o ambiente virtual**
```bash
git clone https://github.com/OscarSCarvalho/webtestai.git
cd webtestai
python -m venv .venv
```
Ative o ambiente:
- Windows (PowerShell): `.venv\Scripts\activate`
- Windows (Git Bash): `source .venv/Scripts/activate`
- macOS/Linux: `source .venv/bin/activate`

**2. Instalar as dependências Python**
```bash
pip install -r webtestai/requirements.txt
```

**3. Instalar os navegadores**
```bash
playwright install chromium     # usado no mapeamento e nos testes Playwright
rfbrowser init                  # usado pelo Robot Framework (Browser Library)
```

**4. Configurar a chave do Gemini**

Crie a chave em [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey), copie `webtestai/config/.env.example` para `webtestai/config/.env` e preencha `GEMINI_API_KEY`. As demais opções estão na [seção 13](#13-configurações-env).

**5. (Opcional) Instalar o Cypress**

Só é necessário para **rodar** testes Cypress pela ferramenta; sem isso, o arquivo `.cy.js` continua sendo gerado. Uma vez só (baixa cerca de 500 MB):
```bash
cd webtestai/cypress_runner
npm install
npx cypress verify          # deve mostrar "Verified Cypress!"
```

> **Git Bash no Windows:** use barras normais nos caminhos (`cd webtestai/cypress_runner`). O Git Bash não entende `C:\...`.

---

## 4. Usando a interface web

```bash
streamlit run app.py
```

No topo há três telas: **Testar** (o fluxo de sempre), **Histórico** (todas as execuções) e **Ambiente** (confere a instalação). Em *Testar*, a tela mostra o progresso em 4 passos: **Escopo → Plano → Execução → Resultado**.

![Plano revisado e resultado na interface](docs/img/interface-plano-resultado.png)

| Passo | O que você faz |
|-------|----------------|
| **1. O que testar** | URL, objetivo, fluxos (um por linha), usuário e senha de login. Em *Mais opções*: outras páginas para mapear e o que fica fora do escopo. Em *Massa de dados*: os dados dos formulários (veja abaixo) |
| **2. Revise o plano** | Tabela com os cenários da IA: marque quais vai rodar. Veja os passos de cada cenário e o código gerado. Fluxos que a IA não conseguiu cobrir aparecem em amarelo, com o motivo |
| **3. Rodar** | Um clique. O teste roda em segundo plano, com o log ao vivo e o botão *Cancelar*. Pode recarregar a página ou ir ao Histórico: o teste continua, e ao voltar a tela retoma o acompanhamento. Clicou em Rodar de novo com um teste em andamento? Ele entra na fila e roda em seguida |
| **4. Resultado** | Placar (cenários, passaram, falharam, % de sucesso), tabela com mensagens de erro, prints das falhas, downloads e quantos tokens da IA o plano usou |

### Histórico e Ambiente

| Tela | O que mostra |
|------|--------------|
| **Histórico** | Todas as execuções: data, site, framework, status (*Na fila*, *Rodando*, *Concluída*, *Falhou*, *Cancelada*), quantos passaram e os tokens da IA. *Abrir* leva o teste de volta para *Testar*, com plano, código e resultado. Testes feitos antes desta versão entram sozinhos no histórico |
| **Ambiente** | *Verificar agora* confere navegadores do Playwright, Robot Browser, Node.js, Cypress, chave do Gemini, banco do histórico e cofre de senhas, dizendo o comando que resolve cada pendência |

### Senhas

A senha do login **não fica gravada** no `escopo.yaml` da pasta do teste, nem nos testes gerados. Ela vai para `webtestai/config/segredos.yaml` (fora do Git, só na sua máquina), e o escopo guarda apenas uma referência, como `senha: ${SEGREDO:login_www_saucedemo_com_standard_user}`. Os testes gerados leem a senha da variável de ambiente `WEBTESTAI_LOGIN_SENHA`, que a ferramenta preenche ao rodar.

Para rodar um teste gerado **por fora** da ferramenta, defina a variável antes:

```bash
# Windows (cmd)
set WEBTESTAI_LOGIN_SENHA=minha_senha
# Linux, Mac ou Git Bash
export WEBTESTAI_LOGIN_SENHA=minha_senha

robot scenarios.robot
```

No Cypress, a variável é `CYPRESS_WEBTESTAI_LOGIN_SENHA`. Num escopo escrito à mão, pode continuar pondo a senha direto (`senha: secret_sauce`) ou usar a referência `${SEGREDO:nome}` com o nome que está no `segredos.yaml`.

### Barra lateral

| Opção | Descrição |
|-------|-----------|
| **Gerar testes em** | Robot, Playwright ou Cypress. Pode trocar depois de gerar o plano: o código é refeito sem chamar a IA |
| Chave do Gemini | Aparece se a chave não estiver no `.env` |
| Usar IA para planejar | Desligado = plano padrão (smoke) |
| Navegador | chromium, firefox ou webkit |
| Mostrar navegador ao rodar | Abre a janela do navegador durante a execução |
| Velocidade | Com o navegador visível, pausa entre cada ação para acompanhar o teste: Normal, Devagar (0,5s), Bem devagar (1s) ou Passo a passo (2s) |
| Máximo de cenários | Limite do plano (padrão 8) |
| Escopo salvo | Carrega um `.yaml` e preenche o formulário inteiro (veja os prontos em `exemplos/`) |

### Botões

| Botão | Onde | O que faz |
|-------|------|-----------|
| **Novo teste** | Cabeçalho | Limpa o formulário e o plano (os testes gerados continuam em `webtestai/reports/`) |
| **Escuro / Claro** | Cabeçalho | Alterna o tema |
| **Salvar testes** | Passo 2 | Baixa um `.zip` com o plano, os testes de cada framework gerado, relatórios e escopo (sem a senha) |
| **Apagar testes** | Passo 2 | *Apagar este teste* ou *Apagar todos os testes gerados* |
| **Relatório** / **Log da execução** | Resultado | `relatorio.html` e `execucao.log`, em qualquer framework |
| **Relatório Robot** / **Log Robot** | Resultado | `report.html` e `log.html` nativos (só Robot) |

![Interface no tema escuro](docs/img/interface-escuro.png)

### Massa de dados

Os dados usados nos formulários (nome, CPF, e-mail, endereço...) ficam numa tabela **Campo / Valor** dentro do passo 1, sem mexer em código ou no `escopo.yaml`.

![Massa de dados na interface](docs/img/interface-massa.png)

| Ação | Como |
|------|------|
| Editar um valor | Clique na célula e digite |
| Criar um campo | **+** acima da tabela (ex: campo `matricula` vira `${MATRICULA}`) |
| Apagar um campo | Marque a linha e use a lixeira |
| **Salvar como padrão** | Grava em `webtestai/config/massa.yaml` e vale para todos os testes seguintes. O arquivo fica fora do Git |
| **Restaurar original** | Apaga o `massa.yaml` e volta para a massa que vem com a ferramenta |

Sem salvar como padrão, a tabela vale só para o teste atual. Nos fluxos, cite o campo como variável: *"Cadastrar cliente com `${CPF}` e `${EMAIL}`"*. Ao carregar um escopo `.yaml`, a `massa_de_dados` dele preenche a tabela por cima do padrão.

Com login no escopo, `${LOGIN}` e `${SENHA}` são **sempre** o usuário e a senha do login, mesmo que a tabela tenha outros valores. Para usar outra senha num fluxo (ex.: cadastro ou troca de senha), crie um campo próprio, como `senha_nova` → `${SENHA_NOVA}`.

> **A IA não vê os valores da massa.** Ela recebe só o nome da variável e o formato (ex: `${CPF}` → `999.999.999-99`, `${NOME}` → `xxxxx`). Os valores reais entram só nos testes gerados, na sua máquina.

> A interface só chama a mesma ferramenta da linha de comando (`webtestai/main.py`). Tudo fica em `webtestai/reports/`.

---

## 5. Escrevendo o escopo

O escopo diz à IA **o que testar**. Na interface ele é o formulário; na linha de comando, um arquivo `.yaml` (o exemplo está em `webtestai/escopo.yaml`). Crie um por sistema.

```yaml
url: https://www.saucedemo.com/

objetivo: >
  Loja virtual de treino. Validar login, adição de produtos ao carrinho e início do checkout.

fluxos:
  - Login com usuário e senha válidos deve abrir a página de produtos (inventory)
  - Login com senha errada deve mostrar a mensagem Username and password do not match
  - Login com o usuário locked_out_user deve mostrar a mensagem has been locked out
  - Adicionar um produto ao carrinho deve mostrar 1 no ícone do carrinho
  - No carrinho, clicar em Checkout deve abrir o formulário com nome, sobrenome e CEP

fora_do_escopo:
  - Menu lateral (About, Reset App State)
  - Links de redes sociais do rodapé

login:
  usuario: standard_user
  senha: secret_sauce

paginas_extras:
  - https://www.saucedemo.com/cart.html
  - https://www.saucedemo.com/checkout-step-one.html

max_cenarios: 8
```

### Campos

| Campo | Obrigatório | Descrição |
|-------|-------------|-----------|
| `url` | Sim | Página inicial. Na linha de comando, a URL passada como argumento tem prioridade |
| `objetivo` | Recomendado | O que o sistema faz e o que deve ser validado (1 a 3 frases) |
| `fluxos` | Recomendado | Um fluxo por linha. Cada um vira pelo menos 1 cenário |
| `fora_do_escopo` | Não | O que a IA não deve testar |
| `login.usuario` / `login.senha` | Não | Ativa o login automático antes de mapear as páginas internas |
| `login.url` | Não | Página de login, se for diferente da `url` |
| `login.usuario_campo` / `senha_campo` / `botao_entrar` | Não | Seletores (formato Playwright, ex: `#user-name`), só se a detecção automática falhar |
| `paginas_extras` | Não | Outras páginas para mapear, acessadas depois do login |
| `max_cenarios` | Não | Limite de cenários (padrão 8) |
| `massa_de_dados` | Não | Dados para formulários (`${NOME}`, `${EMAIL}`, `${CPF}`, `${CNPJ}`...). Com login no escopo, `${LOGIN}` e `${SENHA}` passam a ser as credenciais do login. Valores omitidos usam a massa padrão (a salva pela interface em `config/massa.yaml` ou, sem ela, a de `core/scope.py`) |

### Dicas para bons fluxos

- **Escreva o resultado esperado:** "Login com senha errada **deve mostrar a mensagem** ...".
- **Se souber a mensagem exata, inclua no fluxo, sem aspas.** A IA usa esse texto na verificação.
- **Mapeie as telas que o fluxo usa:** apareceu *"Não coberto: tela X não foi mapeada"*? Acrescente a URL em *Outras páginas*.
- **Para "deve abrir a página X"**, basta a IA verificar a URL; a página de destino não precisa estar mapeada.
- **Cenário negativo** (campo inválido ou vazio): o balão de validação do navegador ("Preencha este campo") não é texto da página. Escreva "deve continuar na página de cadastro".

---

## 6. Linha de comando

```bash
# Gera plano e testes, valida e NÃO executa (para revisar o plano.json)
python main.py --escopo webtestai/escopo.yaml --so-plano

# Gera e executa, com o navegador visível, em Playwright
python main.py --escopo webtestai/escopo.yaml --headed --framework playwright

# Sem argumentos: usa webtestai/escopo.yaml se existir
python main.py

# Só a URL, sem escopo: apenas smoke test
python main.py https://seusite.com

# Só mapear os elementos (gera elements.json)
python main.py --escopo webtestai/escopo.yaml --only-scrape

# Sem IA (não precisa de chave)
python main.py --escopo webtestai/escopo.yaml --no-ai
```

| Opção | Descrição |
|-------|-----------|
| `url` | URL do sistema (opcional se estiver no escopo) |
| `--escopo ARQUIVO` | Arquivo YAML de escopo |
| `--framework` | `robot` (padrão), `playwright` ou `cypress` |
| `--so-plano` | Gera `plano.json` e os testes, valida e para |
| `--headed` | Mostra o navegador |
| `--lento MS` | Pausa em milissegundos entre cada ação (ex: `--headed --lento 800`) |
| `--only-scrape` | Só mapeia os elementos |
| `--no-ai` | Plano padrão (smoke), sem chamar a IA |
| `--browser` | `chromium`, `firefox` ou `webkit` |
| `--saida PASTA` | Grava tudo nessa pasta (usado pela interface) |
| `--no-report` | Não abre o relatório no final |

`python main.py` na raiz encaminha para `webtestai/main.py`; os dois aceitam as mesmas opções.

**Menu no terminal:** `python run_interactive.py` pergunta o escopo, o modo (completo, sem IA, só mapear, só plano), o navegador e o framework.

---

## 7. Frameworks gerados

Os três saem do mesmo `plano.json`, com os mesmos seletores e os mesmos ajustes automáticos.

| Framework | Arquivo | Como roda | Rodar por fora da ferramenta |
|-----------|---------|-----------|------------------------------|
| **Robot Framework** | `scenarios.robot` | Browser Library (Playwright) | `robot scenarios.robot` |
| **Playwright** | `test_cenarios.py` + `conftest.py` | Python + pytest, print da tela nas falhas | `pytest test_cenarios.py -v` |
| **Cypress** | `cenarios.cy.js` | Pasta `webtestai/cypress_runner` (Node + Cypress) | Copie para `cypress/e2e/` de um projeto Cypress e rode `npx cypress run` |

Como cada framework trata os casos especiais:

| Situação | Robot | Playwright | Cypress |
|----------|-------|------------|---------|
| Iframe | `css=#frame >>> seletor` | `frame_locator()` | `contentDocument.body` + `cy.wrap` (sem plugin) |
| Alerta / prompt | `Handle Future Dialogs` | `page.once("dialog")` | `cy.on('window:confirm')` + `cy.stub(prompt)` |
| Nova aba | `Switch Page NEW` | `context.expect_page()` | Abre na mesma aba e volta (o Cypress não controla abas) |
| Submenu (hover) | `Hover` no menu | `.hover()` | `.trigger('mouseover')` + `click({force:true})` |
| Anúncios | Regras de DNS do Chromium | `context.route` | `cy.intercept` |
| Login | Keyword `Fazer Login` | Função `fazer_login(page)` | Função `login()` |

---

## 8. Testes de API REST

Escolha **API REST** no topo do formulário (passo 1). O fluxo é o mesmo da Web: você descreve o que testar, a IA planeja, você revisa e a ferramenta roda.

| Campo | O que pôr |
|-------|-----------|
| **URL base da API** | Onde a API responde (ex: `https://api.minhaempresa.com/v1`). Os caminhos do OpenAPI entram depois dela |
| **OpenAPI / Swagger** | URL do arquivo ou envie o arquivo (`.json` ou `.yaml`). Aceita OpenAPI 3.x e Swagger 2.0 |
| **Objetivo e fluxos** | Como na Web, um fluxo por linha, com o resultado esperado (ex: *Criar pedido sem cliente devolve 422*) |
| **É ambiente de teste** | Marcado, a IA pode usar POST, PUT, PATCH e DELETE. **Desmarcado, só consultas (GET)**: o validador descarta qualquer cenário que altere dados. Nunca marque numa API de produção |
| **Autenticação** | Token Bearer, chave de API (cabeçalho ou endereço) ou usuário e senha. Vai para o cofre de senhas e é enviada em toda requisição. Se a API tem uma operação de login, deixe *Nenhuma* e descreva o login nos fluxos: a IA faz o login, guarda o token e o usa nas chamadas seguintes |

Na barra lateral, os frameworks passam a ser **Robot** e **pytest**. O resto (histórico, fila, cancelar, relatório) funciona igual.

**Como a IA planeja:** cada operação do OpenAPI vira um código (`OP1`, `OP2`...) e a IA só pode citar esses códigos. As ações do plano são:

| Ação | O que faz |
|------|-----------|
| `requisitar` | Chama a operação, com os parâmetros (caminho, consulta, cabeçalho) e o corpo JSON |
| `guardar_como` | Guarda um campo da resposta (ex: `id`) numa variável, para usar depois como `${id}` |
| `autenticar` | Daí em diante, envia `Authorization: Bearer <variável>` (token de um login feito no próprio cenário) |
| `verificar_status` | Código HTTP esperado |
| `verificar_campo` | Valor de um campo da resposta (`dados.itens[0].id`); sem valor, confere só que existe |
| `verificar_header` | Trecho de um cabeçalho da resposta |
| `verificar_schema` | Confere a resposta contra o schema do OpenAPI para o status recebido |
| `verificar_tempo` | Tempo máximo de resposta, em milissegundos |

O validador descarta, explicando o motivo em *Não coberto*: operação que não existe, parâmetro inventado ou faltando, variável usada antes de ser guardada, corpo que não é JSON, cenário sem verificação e, fora de ambiente de teste, qualquer operação que altere dados. Em APIs grandes (mais de 60 operações), a IA recebe só as operações ligadas aos fluxos do escopo.

**Testes gerados:**

| Framework | Arquivos | Rodar por fora da ferramenta |
|-----------|----------|------------------------------|
| **Robot Framework** | `api.robot` (RequestsLibrary) + `apoio_api.py` + `contratos.json` | `robot api.robot` |
| **pytest** | `test_api.py` (httpx) + `apoio_api.py` + `contratos.json` | `pytest test_api.py -v` |

`apoio_api.py` tem as verificações (iguais nos dois frameworks) e `contratos.json` os schemas das respostas. Com autenticação no escopo, defina `WEBTESTAI_API_SEGREDO` antes de rodar por fora. Para apontar os testes para outro endereço sem gerar de novo, defina `WEBTESTAI_API_URL`.

**Checagem extra de contrato (opcional, sem IA):** com o [Schemathesis](https://schemathesis.readthedocs.io/) instalado (`pip install schemathesis`), aparece em *Rodar os testes* a opção de também gerar muitas requisições automáticas a partir do OpenAPI e conferir as respostas (erros 500, status e formatos fora do contrato). Sem ambiente de teste, só GET. O resumo entra no `relatorio.html` e o log completo em `schemathesis.log`.

**Variáveis prontas:** `${UNICO}` (8 dígitos que mudam a cada execução) e `${HOJE}` (data AAAA-MM-DD). A IA usa `${UNICO}` em campos que a API não deixa repetir, como e-mail ou CPF (`teste${UNICO}@empresa.com`), para o teste poder rodar várias vezes sem "já cadastrado".

**Testar a ferramenta contra várias APIs (bateria):** para medir se a IA se perde em APIs diferentes, rode na raiz `python tests/bateria_api.py`. Ela roda cada API do zoológico (`tests/regressao_api/zoo.py`: pedidos, clientes e uma API com 200 operações) e algumas públicas (Petstore, httpbin, FakeRESTApi), 3 vezes cada, com o Gemini de verdade. Em cada rodada, executa Robot e pytest. O relatório sai em `webtestai/reports/bateria_<data>/relatorio.html`, com:
- cenários aproveitados e descartados, e os motivos de descarte;
- quanto passou em cada framework, as diferenças entre Robot e pytest e a variação entre as rodadas;
- os fluxos que ficaram sem cenário e os tokens gastos.

Cada falha vem classificada como IA, ferramenta, API ou rede. As opções são `--rodadas 1`, `--so-locais` (sem internet), `--alvos pedidos,petstore` e `--simulado` (sem Gemini). Para usar o zoológico na interface, rode `python tests/regressao_api/zoo.py`, que sobe as APIs nas portas 8771 a 8773 com o OpenAPI em `/openapi.json`.

**Exemplo pronto:** a pasta [`exemplos/api/`](exemplos/api/) tem escopos da *Loja API*, uma API de demonstração que vem com a ferramenta. Suba a API com `python tests/regressao_api/servidor_api.py` (fica em `http://127.0.0.1:8770`) e carregue `exemplos/api/loja_api.yaml` na interface.

---

## 9. Testes de app Android (Mobile)

Escolha **App Android** no topo do formulário (passo 1). O fluxo é o mesmo da Web: a ferramenta abre o app no aparelho, explora as telas, a IA planeja, você revisa e a ferramenta roda.

**O que instalar (uma vez):**

| O quê | Como |
|-------|------|
| Android SDK | Instale o [Android Studio](https://developer.android.com/studio) e defina `ANDROID_HOME` (ex: `C:\Users\<você>\AppData\Local\Android\Sdk`). Crie um emulador em *Device Manager* ou conecte um celular com depuração USB ligada |
| Appium | Com o Node.js instalado: `npm install -g appium` e `appium driver install uiautomator2` |
| Bibliotecas Python | Já estão no `requirements.txt` (`robotframework-appiumlibrary` e `Appium-Python-Client`) |

A tela **Ambiente** mostra o que falta e tem o botão **Ligar emulador**. Não é preciso subir o Appium nem ligar o emulador à mão: ao testar, o Web Testaí sobe o Appium local e, se nenhum aparelho estiver ligado e o escopo tiver um emulador, liga esse emulador (log em `webtestai/dados/emulador.log`).

| Campo | O que pôr |
|-------|-----------|
| **App Android (.apk)** | Caminho do `.apk` nesta máquina (relativo à pasta `webtestai/` ou completo), ou envie o arquivo. O enviado fica em `webtestai/dados/apps/` (fora do Git) |
| **Pacote do app já instalado** | No lugar do `.apk`, quando o app já está no aparelho (ex: `com.empresa.app`) |
| **Objetivo e fluxos** | Como na Web, um fluxo por linha, com o resultado esperado (ex: *Login com usuário bloqueado deve mostrar "Sorry this user has been locked out."*) |
| **Usuário e senha de login** | Opcional. A ferramenta acha a tela com campo de senha, entra e mapeia a tela seguinte. A senha vai para o cofre |
| **Aparelho** | O emulador a usar e o endereço do Appium. Vazio: o aparelho que estiver ligado e o Appium local |
| **Caminhos até telas que dependem de estado** | Em *Mais opções*. Toques pelos textos, separados por `>`, a partir do app recém-aberto (ex: `Sauce Labs Backpack > Add to cart > View cart`). Para telas que a exploração não alcança sozinha, como o carrinho com produto |

Na barra lateral, os frameworks passam a ser **Robot** e **pytest**, e a velocidade vira *Velocidade no aparelho* (pausa entre as ações para acompanhar no emulador).

**Como o mapeamento funciona:** com o app limpo, a ferramenta lê a tela inicial (`T1`) e toca nos elementos, primeiro os que combinam com as palavras do escopo, anotando para qual tela cada toque leva. Explora até 15 telas, a 2 toques de profundidade, em no máximo 5 minutos, e não toca em botões perigosos (sair, apagar, pagar, comprar...). Depois segue os caminhos extras e faz o login. Cada tela vira um print em `telas/T1.png`, `T2.png`... (aparecem na interface, em *Telas mapeadas no aparelho*) e tudo vai para `telas.json`. Cada elemento ganha um localizador único na tela, nesta ordem: descrição de acessibilidade (`content-desc`) → `resource-id` → texto exato → item de lista → posição.

**Como a IA planeja:** cada tela vira um código (`T1`, `T2`...) e cada elemento outro (`M1`, `M2`...), com *como chegar* (os toques a partir da `T1`) e *leva a* (para onde o toque vai). Todo cenário começa com o app recém-aberto. As ações do plano são:

| Ação | O que faz |
|------|-----------|
| `login` | Entra com o usuário e a senha do escopo |
| `tocar` / `preencher` | Toca no elemento / digita no campo |
| `marcar` / `desmarcar` | Deixa a caixa ou chave marcada / desmarcada |
| `voltar` | Botão voltar do Android |
| `rolar_ate` | Rola a tela até aparecer o texto |
| `verificar_tela` | A tela esperada está aberta (ex: `T3`) |
| `verificar_texto` / `verificar_sem_texto` | O texto aparece / não aparece na tela |
| `verificar_visivel` | O elemento está na tela |
| `verificar_valor` | O texto do elemento (ex: o contador do carrinho) |
| `verificar_marcado` / `verificar_desmarcado` | Estado da caixa ou chave |

O validador descarta cenário com elemento ou tela inventados, ação inválida ou sem verificação (vai para *Não coberto*, com o motivo) e põe sozinho os toques que levam até a tela de cada elemento, quando a IA esquece de abrir o menu antes de tocar num item dele.

**Testes gerados:**

| Framework | Arquivos | Rodar por fora da ferramenta |
|-----------|----------|------------------------------|
| **Robot Framework** | `mobile.robot` (AppiumLibrary) | `robot mobile.robot` |
| **pytest** | `test_mobile.py` (Appium-Python-Client) + `apoio_mobile.py` | `pytest test_mobile.py -v` |

Nos dois, cada ação espera o elemento aparecer (até 10 segundos) e rola a tela para achá-lo; avisos do Android por cima do app (permissão, compatibilidade) são fechados sozinhos. Para rodar por fora, deixe o Appium no ar e um aparelho ligado; com login no escopo, defina `WEBTESTAI_LOGIN_SENHA`.

**iOS:** o perfil do aparelho já guarda a plataforma, mas só há execução Android.

**Exemplos prontos** (pasta [`exemplos/mobile/`](exemplos/mobile/); as instruções para baixar cada `.apk` estão no começo do arquivo):

| Escopo | App | O que testa |
|--------|-----|-------------|
| `mydemoapp.yaml` | *My Demo App* (Sauce Labs) | Login válido, bloqueado e sem usuário, produto no carrinho, carrinho e checkout pedindo login |
| `mydemoapp_compra.yaml` | *My Demo App* (o mesmo `.apk`) | Ordenação por preço, quantidade do produto, remover do carrinho, avaliação com estrelas, tela About e checkout logado até o endereço de entrega |
| `apidemos.yaml` | *ApiDemos* (Appium) | Componentes nativos: caixa de marcar, opção (rádio), chave liga/desliga, campo de texto, diálogo com OK e Cancel e preferência que habilita outra |

---

## 10. Saídas e relatório

Cada execução cria uma pasta em `webtestai/reports/` com o nome `dominio_AAAAMMDD_HHMMSS`:

```
reports/www_saucedemo_com_20261128_131500/
├── escopo.yaml        ← o que foi pedido, sem a senha (usado para trocar de framework)
├── elements.json      ← elementos mapeados, com uid, e dados do login (sem senha)
├── plano.json         ← cenários da IA + fluxos não cobertos
├── scenarios.robot    ← Robot Framework          ┐
├── test_cenarios.py   ← Playwright (+conftest.py) ├ conforme os frameworks gerados
├── cenarios.cy.js     ← Cypress                  ┘
├── relatorio.html     ← relatório do Web Testaí (qualquer framework)
├── execucao.log       ← tudo o que apareceu durante a execução
├── uso_ia.json        ← tokens que a IA usou para fazer o plano
└── report.html, log.html, output.xml   ← nativos do Robot (só Robot)
```

Num teste de API, no lugar de `elements.json` e dos arquivos da Web ficam `operacoes.json` (operações lidas do OpenAPI), `openapi.json` (cópia do arquivo original), `api.robot` ou `test_api.py`, `apoio_api.py`, `contratos.json` e, com a checagem extra, `schemathesis.log`.

### relatorio.html

![Relatório HTML do Web Testaí](docs/img/relatorio.png)

Um único arquivo, que abre em qualquer navegador e pode ser enviado por e-mail:
- placar e barra de sucesso;
- cada cenário com status, tempo, fluxo do escopo e passos em português (`preencher "Usuário" → oscar`);
- falhas primeiro e já abertas, com a mensagem de erro e o **print da tela embutido**;
- fluxos não cobertos pelo plano.

---

## 11. Como funciona por dentro

```
escopo ─┐
        ▼
[1 Mapeamento] → [2 IA: plano.json] → [3 Validador] → [4 Ajustes] → [5 Gerador] → [6 Validação] → [7 Execução] → [8 Relatório]
  mapeador.py      ia/adaptador.py      validador.py    validador.py   geradores/     motor.py        motor.py        relatorio.py
```

Quem conduz as etapas é `nucleo/orquestrador.py`. Cada tipo de teste (Web, API e Mobile, em `modalidades/web/`, `modalidades/api/` e `modalidades/mobile/`) implementa o mesmo contrato, então o resto do fluxo é o mesmo para os três. Detalhes em [`webtestai/README.md`](webtestai/README.md).

| Etapa | O que acontece |
|-------|----------------|
| **1. Mapeamento** | Abre o site, bloqueia anúncios, faz login, mapeia a página inicial, a pós-login e as páginas extras. Lê iframes e clica em abas e combos para achar o que está escondido |
| **2. Plano (IA)** | Gemini recebe o escopo, os nomes e formatos da massa de dados (nunca os valores) e os elementos por página; devolve JSON (schema forçado, temperatura 0.2) citando elementos pelo `uid` |
| **3. Validador** | Descarta cenários com `uid` inexistente, ação inválida, valor faltando, `login` sem login no escopo ou sem nenhuma verificação. Vira "Não coberto", com o motivo |
| **4. Ajustes automáticos** | Navegação automática, abertura de aba/lista/submenu antes de usar o item, `selecionar` em combo customizado vira clique na opção, aspas removidas dos valores |
| **5. Gerador** | Converte em Robot, Playwright ou Cypress, com os seletores do mapeamento |
| **6. Validação** | Robot: estrutura do `.robot`. Playwright: `pytest --collect-only`. Cypress: `node --check` |
| **7. Execução** | Roda no framework escolhido; resultados lidos de `output.xml` (Robot) ou `junit.xml` (Playwright e Cypress) |
| **8. Relatório** | `relatorio.html` + `execucao.log` |

### Por que em duas etapas?

No início, a IA recebia só a URL e a ordem "gere no mínimo 5 cenários", escrevia o `.robot` inteiro e inventava seletores: os testes eram aleatórios. Agora a IA só **planeja** dentro do escopo, e o código faz o resto. Isso também permite gerar os três frameworks do mesmo plano.

### O plano (`plano.json`)

```json
{
  "cenarios": [
    {
      "nome": "Login Senha Invalida",
      "fluxo": "Login com senha errada deve mostrar mensagem de erro",
      "tags": ["negativo"],
      "passos": [
        { "acao": "preencher", "elemento": "E1", "valor": "${LOGIN}" },
        { "acao": "preencher", "elemento": "E2", "valor": "errada" },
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

### Ações do plano

| Ação | Usa | Observação |
|------|-----|------------|
| `abrir` | valor (URL ou caminho) | |
| `login` | — | Login configurado no escopo |
| `clicar` | elemento | Itens escondidos (submenu, aba, opção de combo) são abertos antes, automaticamente |
| `preencher` | elemento + valor | Valor vazio = limpar |
| `selecionar` | elemento + valor | Para `<select>`; em combo customizado vira clique na opção |
| `marcar` / `desmarcar` | elemento | Checkbox e rádio |
| `pressionar` | valor (tecla) | Enter, Tab, Escape |
| `passar_mouse` | elemento | |
| `abrir_nova_aba` | elemento | Já confere que a aba nova abriu |
| `aceitar_alerta` | valor opcional (texto do prompt) | **Antes** do clique que abre o alerta |
| `cancelar_alerta` | — | **Antes** do clique que abre o alerta/confirm |
| `verificar_visivel` | elemento | |
| `verificar_texto` | valor | Texto em qualquer lugar da página |
| `verificar_valor` | elemento + valor | Vazio = campo limpo; em `<select>` confere a opção escolhida |
| `verificar_marcado` / `verificar_desmarcado` | elemento | |
| `verificar_url` / `verificar_titulo` | valor | Contém o trecho |

### Ajustes automáticos

- **Navegação automática:** se um passo usa um elemento de outra página e a ferramenta sabe onde está (início, depois de `abrir`, depois de `login` ou depois de clicar num link com `href`), insere a navegação. Depois de clicar num botão, a página fica "desconhecida" e nada é inserido.
- **Conteúdo escondido:** antes de usar um item com `abre_com`, abre o submenu (hover), a aba ou a lista (clique), sem repetir se já estiver aberto.
- **Combo customizado:** `selecionar` num campo que não é `<select>` vira clique na opção com aquele texto. Se a IA escolheu o campo errado e a opção existe em outro combo da página, usa o combo certo.
- **Aspas:** valores copiados com aspas do fluxo são limpos.

---

## 12. Mapeamento de elementos

O scraper executa JavaScript na página renderizada e captura só elementos **visíveis**, mais o conteúdo escondido que ele mesmo revela.

### O que é capturado

| Critério | Tipo |
|----------|------|
| `<a>`, `role="link"` | link |
| `<button>`, `role="button"` | button |
| `<input>`, `<select>`, `<textarea>` | input / select / textarea (com todas as opções do `<select>`, até 200) |
| `role="tab"`, `"checkbox"`, `"radio"`, `"switch"`, `"menuitem"` | tab / checkbox / radio / switch / menu_item |
| Abas, `role="combobox"`, select2, multiselect, menus dropdown (`dropdown-toggle`, `dropdown-tab`, `aria-haspopup`) | Gatilho clicável, mesmo sem texto |
| `onclick`, `ng-click`, `@click`, `tabindex>=0`, `cursor:pointer` com texto | interactive |

- **Rótulos:** `<label>` não vira elemento; o texto dele vai para o campo, mesmo quando o site não liga o rótulo ao campo (procura ao lado e no `.form-group`).
- **Sem duplicados:** cada elemento é identificado pelo seletor único; contêiner que só embrulha um link com o mesmo texto e listas que só agrupam opções são ignorados.
- **Navbar e rodapé** repetidos em várias páginas entram uma vez só.

### Seletor único

O scraper testa candidatos **no navegador** e fica com o primeiro que encontra **exatamente 1 elemento**:

```
1. id                     → #login-button
2. data-testid / data-cy  → [data-testid="add-to-cart"]
3. name + value (rádio)   → input[name="radiooptions"][value="Male"]
4. name                   → input[name="email"]
5. placeholder            → input[placeholder="First Name"]
6. ng-model / formcontrolname / v-model
7. aria-label / title / alt
8. type (se único)        → input[type="email"]
9. href (links)           → a[href="WebTable.html"]
10. classes               → button.btn.btn-primary
11. texto visível exato   → button:text-is("Add") >> visible=true >> nth=0
12. caminho na árvore     → form > div:nth-of-type(3) > input   (último recurso)
```

Seletores por texto usam o **texto visível exato** (`:text-is`), e não o nome de acessibilidade (`role=...[name]`), que pode vir diferente ou oculto (ex: o botão "Add" do OrangeHRM). E sempre escolhem o primeiro elemento **visível** (`>> visible=true`), pulando cópias escondidas do mesmo texto.

### Conteúdo escondido, iframes e anúncios

| Situação | Como é mapeado |
|----------|----------------|
| Submenu que abre no hover (*SwitchTo → Windows*) | Item com `abre_com` = menu, modo hover |
| Abas (`role=tab`, `data-toggle=tab`) | O scraper clica em cada aba e captura o que aparece (modo clique) |
| Combos customizados e multiselect | Clica no campo e captura as opções |
| Menus dropdown que só existem depois do clique (ex: menu do usuário com Logout no OrangeHRM) | Clica no gatilho e captura os itens (modo clique) |
| Iframes visíveis (até 5, inclusive aninhados) | Lidos no estado inicial da página; iframes que só aparecem numa aba ficam ligados a ela |
| Alertas do navegador | Não são elementos: ações `aceitar_alerta` / `cancelar_alerta` |
| Anúncios (Google Ads, DoubleClick, Taboola...) | Bloqueados no mapeamento e na execução (`BLOQUEAR_ANUNCIOS`) |

---

## 13. Configurações (`.env`)

Arquivo `webtestai/config/.env` (modelo em `.env.example`):

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `GEMINI_API_KEY` | — | Chave do Gemini. Sem ela, plano padrão (smoke) |
| `AI_MODEL` | `gemini-3.5-flash` | Modelo do Gemini. Se o Google desligar o modelo (erro 404), troque aqui |
| `AI_TEMPERATURE` | `0.2` | Baixa = previsível. Não suba acima de 0.5 |
| `DEFAULT_BROWSER` | `chromium` | `chromium`, `firefox` ou `webkit` |
| `BROWSER_CHANNEL` | — | Canal do navegador (ex: `chrome`, `msedge`) |
| `HEADLESS` | `true` | `true` = sem janela |
| `PAGE_TIMEOUT` | `30` | Segundos para carregar cada página no mapeamento |
| `SCRAPE_IDLE_WAIT` | `3` | Segundos esperando a página "acalmar". Aumente se vierem poucos elementos |
| `MAX_ELEMENTS_PER_TYPE` | `40` | Máximo de elementos por tipo, por página |
| `BLOQUEAR_ANUNCIOS` | `true` | Bloqueia domínios de anúncio |

O limite de tokens (`AI_MAX_TOKENS`) fica em `config/settings.py`.

> **Privacidade:** no plano gratuito da API, o Google pode usar os dados enviados para melhorar os produtos dele. A IA recebe textos, rótulos e URLs das telas, mas não os valores da massa de dados (só o formato). Para sistemas internos ou de clientes, use o plano pago do Gemini ou desligue a IA.

---

## 14. Estrutura do repositório

```
webtestai/                         ← raiz do repositório
├── README.md                      ← esta documentação
├── app.py                         ← interface web (streamlit run app.py)
├── main.py                        ← atalho para webtestai/main.py
├── run_interactive.py             ← menu no terminal
├── .streamlit/config.toml         ← opções da interface
├── docs/img/                      ← prints usados no README
├── exemplos/                      ← escopos prontos dos sites validados (api/: de API; mobile/: de app Android)
├── pytest.ini                     ← configuração da suíte de testes da ferramenta
├── tests/                         ← testes da própria ferramenta (python -m pytest tests)
│   ├── unidade/                   ← validador, massa, seletores Cypress
│   ├── regressao_web/             ← sites locais, IA simulada, fotografias dos testes gerados
│   ├── regressao_api/             ← Loja API local (servidor_api.py), OpenAPI, fotografias dos testes de API
│   └── regressao_mobile/telas/    ← XML de telas reais do My Demo App (testes do leitor de tela sem aparelho)
│
└── webtestai/                     ← código da ferramenta
    ├── README.md                  ← guia rápido para quem mexe no código
    ├── main.py                    ← CLI: lê os parâmetros e chama o orquestrador
    ├── trabalhador.py             ← roda a fila (a interface o sobe sozinha)
    ├── escopo.yaml                ← escopo de exemplo
    ├── requirements.txt
    ├── config/
    │   ├── settings.py            ← lê o .env
    │   └── .env.example
    ├── core/
    │   ├── models.py              ← WebElement (best_locator, for_ai) e PageScrapeResult
    │   ├── scope.py               ← leitura do escopo + massa de dados padrão
    │   └── logger.py              ← saída colorida e tempo de cada etapa
    ├── nucleo/                    ← comum a todas as modalidades
    │   ├── contratos.py           ← Inventario, PedidoIA, PedidoExecucao, Resultado, Modalidade, Motor
    │   ├── orquestrador.py        ← fluxo: mapear, planejar, validar, gerar, executar, relatório
    │   ├── resultados.py          ← leitura de resultados no formato comum
    │   ├── relatorio.py           ← relatorio.html
    │   ├── segredos.py            ← cofre de senhas (config/segredos.yaml)
    │   ├── armazenamento.py       ← histórico em SQLite (dados/webtestai.db); único lugar com SQL
    │   └── fila.py                ← fila de execução e trabalhador em segundo plano
    ├── ia/                        ← a IA só planeja
    │   ├── adaptador.py           ← ponto único para qualquer provedor + registro de tokens
    │   ├── planejador.py          ← monta o pedido; massa vai só como formato
    │   └── provedores/gemini.py   ← chamada ao Gemini
    ├── modalidades/
    │   ├── web/                   ← testes de navegador
    │   │   ├── modalidade.py      ← liga tudo ao contrato
    │   │   ├── mapeador.py        ← login, mapeamento, abas/combos, iframes, anúncios
    │   │   ├── catalogo.py        ← ações, regras da IA e schema do plano
    │   │   ├── validador.py       ← validador e ajustes dos passos
    │   │   ├── geradores/         ← robot.py, playwright.py, cypress.py
    │   │   └── motor.py           ← validação e execução
    │   ├── api/                   ← testes de API REST: mapeador (OpenAPI), catálogo, validador,
    │   │                             geradores (Robot e pytest), apoio_api.py e motor
    │   └── mobile/                ← app Android: aparelho (Appium/emulador), tela (XML), mapeador,
    │                                 catálogo, validador, geradores (Robot e pytest), apoio_mobile.py e motor
    ├── modules/                   ← repasses para os novos lugares (saem numa fase seguinte) + reporter.py
    ├── cypress_runner/            ← pasta para rodar Cypress (npm install uma vez)
    ├── dados/                     ← banco do histórico e apps/ (.apk) (ignorado pelo git)
    └── reports/                   ← saídas (ignorado pelo git)
```

**Antes de mexer no código**, rode `python -m pytest tests -m "not lento"` na raiz (cerca de 40 segundos). A suíte compara os testes gerados com fotografias guardadas e acusa qualquer mudança. Detalhes em [`webtestai/README.md`](webtestai/README.md#testar-mudanças).

---

## 15. Solução de problemas

### Plano e IA

| Sintoma | Causa e solução |
|---------|-----------------|
| **"Não coberto: ... não foi mapeada"** | A IA não achou os elementos do fluxo. Acrescente a URL da tela em *Outras páginas* ou confira se o login funcionou |
| **"Cenário descartado: elemento 'E99' não foi mapeado"** | A IA citou um elemento inexistente e o validador barrou. Se for frequente, deixe os fluxos mais específicos |
| **Poucos cenários** | Prefira `gemini-3.5-flash` a `-lite`; escreva um fluxo por linha |
| **Erro 404 ao chamar o Gemini** | Modelo desligado pelo Google. Troque `AI_MODEL` no `.env` ([lista de modelos](https://ai.google.dev/gemini-api/docs/models)) |
| **Erro 429** | Limite do plano gratuito. A ferramenta tenta de novo sozinha; se persistir, espere alguns minutos |
| **Erro 400/403** | Confira a `GEMINI_API_KEY` |

### Mapeamento

| Sintoma | Causa e solução |
|---------|-----------------|
| **"Login automático falhou"** | Informe `usuario_campo`, `senha_campo` e `botao_entrar` no escopo |
| **"a tela de login não sumiu após entrar"** | O login não terminou em 20s: usuário/senha errados (em demos públicos, alguém pode ter trocado a senha), captcha ou site muito lento. Teste o login manualmente no navegador |
| **Poucos elementos capturados** | Rode `--only-scrape` e veja o `elements.json`. Aumente `PAGE_TIMEOUT` / `SCRAPE_IDLE_WAIT`. Use *Mostrar navegador* para ver se há captcha |
| **Mapeamento lento** | Normal em sites pesados (ex: Amazon). O log mostra `⏱ etapa levou X s`; a espera por página é limitada por `SCRAPE_IDLE_WAIT` |
| **URL termina com `#google_vignette`** | Anúncio de tela cheia. Confira `BLOQUEAR_ANUNCIOS=true` (na execução Robot, o bloqueio usa recurso do Chromium) |

### Execução

| Sintoma | Causa e solução |
|---------|-----------------|
| **Teste falha em `verificar_texto`** | A mensagem real é diferente da que a IA supôs. Escreva o texto exato no fluxo |
| **`Element is not an <input>` / `Not a checkbox`** | Não deve ocorrer com o seletor único; se ocorrer, veja o `css_selector` do elemento no `elements.json` |
| **"Strict mode violation"** | Raro. Edite o seletor no arquivo gerado |
| **"A execução terminou sem gerar resultado"** | O framework parou antes de rodar. A tela mostra o final do log; a causa está lá |
| **Teste fica em "Na fila" e não começa** | Outro teste está rodando. Se nada estiver rodando, abra o Histórico (ele sobe o trabalhador de novo) ou rode `python webtestai/trabalhador.py` para ver o erro |
| **Login falha rodando o teste por fora** | Defina `WEBTESTAI_LOGIN_SENHA` (veja *Senhas*, seção 4) |
| **`No keyword with name 'Fazer Login'`** | Teste mapeado numa versão antiga. Gere o plano de novo |
| **`Executable doesn't exist ... chrome-headless-shell`** | Rode `rfbrowser init` (Robot) ou `playwright install chromium` |
| **Cypress: botão Rodar não aparece** | Instale o Cypress (seção 3, passo 5) e reinicie a interface |
| **Cypress: `WinError 193`** | Corrigido (a ferramenta chama o Node direto). Faça `git pull` |

### API

| Sintoma | Causa e solução |
|---------|-----------------|
| **"O arquivo não parece um OpenAPI"** | O endereço devolveu outra coisa (página HTML, erro). Abra a URL do OpenAPI no navegador e confira se é um JSON/YAML com `openapi:` ou `swagger:` |
| **Todos os cenários de criar/alterar viram "Não coberto"** | O projeto não está marcado como ambiente de teste. Marque só se for uma API de teste |
| **`No module named RequestsLibrary` / `httpx`** | `pip install -r webtestai/requirements.txt` de novo (entraram `robotframework-requests`, `httpx` e `jsonschema`) |
| **401 em tudo** | Confira a autenticação no formulário ou descreva o login nos fluxos |
| **Rodando por fora, 401** | Defina `WEBTESTAI_API_SEGREDO` com o token antes de rodar |

### Windows

| Sintoma | Solução |
|---------|---------|
| **`UnicodeEncodeError`** | `set PYTHONIOENCODING=utf-8` |
| **Git Bash: `cd C:\...` não funciona** | Use barras normais: `cd webtestai/cypress_runner` |
| **`git log` abre uma tela e não sai** | Aperte `q`. Para ver só o último commit: `git log --oneline -1` |

---

## 16. Sites validados

Os escopos usados nesses testes estão na pasta [`exemplos/`](exemplos/), prontos para carregar na interface (*Escopo salvo*) ou rodar com `python main.py --escopo exemplos/<arquivo>.yaml`.

| Site | Escopo pronto | O que foi testado | Resultado |
|------|---------------|-------------------|-----------|
| [demo.automationtesting.in](https://demo.automationtesting.in/) (cadastro) | `automationtesting_cadastro.yaml` | Formulário sem rótulos ligados, rádio, checkbox, Refresh, submenu escondido, anúncio de tela cheia | 8 de 8 |
| [saucedemo.com](https://www.saucedemo.com/) | `saucedemo.yaml` | Login válido, inválido e bloqueado, carrinho, checkout | 8 de 8 em Robot, Playwright e Cypress |
| demo.automationtesting.in (componentes) | `automationtesting_componentes.yaml` | `<select>` longo, select2, multiselect sem texto, alertas, prompt, nova aba, iframe, tabela | 8 de 8 |
| [OrangeHRM](https://opensource-demo.orangehrmlive.com/) | `orangehrm.yaml` | Login lento, menu lateral, cadastro no PIM (com e sem nome), busca no Admin, logout pelo menu do usuário | 8 de 8 em Robot, Playwright e Cypress |

| Loja API (local, `tests/regressao_api/servidor_api.py`) | `api/loja_api.yaml`, `api/loja_api_token.yaml` | Saúde, login por token, criar → consultar → apagar, erros 401/404/422, schema do contrato, autenticação Bearer no escopo | Tudo passando em Robot e pytest |
| [My Demo App](https://github.com/saucelabs/my-demo-app-android) (Android, emulador API 33) | `mobile/mydemoapp.yaml` | Login válido, bloqueado e sem usuário, produto no carrinho (contador), carrinho, checkout pedindo login | 6 de 6 em Robot e pytest |
| My Demo App (o mesmo `.apk`) | `mobile/mydemoapp_compra.yaml` | Ordenação por preço, quantidade 2 no contador do carrinho, remover item, avaliação, About, checkout logado até o endereço | 6 de 6 em Robot e pytest |
| [ApiDemos](https://github.com/appium/android-apidemos) (Android, emulador API 33) | `mobile/apidemos.yaml` | Caixa de marcar, rádio, chave OFF→ON, campo de texto, diálogo OK/Cancel, preferência que habilita outra (o diálogo do WiFi só abre com ela marcada) | 6 de 6 em Robot e pytest |

> A IA pode montar um plano um pouco diferente a cada execução. Se um cenário falhar, gere o plano de novo antes de investigar.

---

## 17. Limitações conhecidas

- **Mobile:** só Android nativo (não há iOS nem WebView). A exploração das telas tem limite (15 telas, 2 toques de profundidade, 5 minutos); telas que dependem de estado entram por *caminhos extras*. Gestos (arrastar, pinça, toque longo) não são gerados.
- **API:** só REST com OpenAPI/Swagger (não há GraphQL nem gRPC); upload de arquivo (`multipart/form-data`) não é gerado.
- **Cypress:** não controla várias abas (o teste de "nova aba" abre na mesma aba e volta); `pressionar` só aceita Enter, Escape, Backspace e setas.
- **Iframes de outra origem:** no Cypress dependem de `chromeWebSecurity: false` (já configurado em `cypress_runner`).
- **Variação da IA:** mesmo com temperatura baixa, dois planos do mesmo escopo podem ser um pouco diferentes. Revise o plano antes de rodar.
- **Captcha e anti-robô:** sites como a Amazon podem bloquear a automação.

---

## 18. Histórico de evolução

| Etapa | O que mudou |
|-------|-------------|
| Escopo + plano em 2 etapas | Fim dos testes aleatórios: a IA planeja dentro do escopo, o código gera os testes e o validador barra elementos inventados |
| Interface web | Formulário → plano → execução → resultado, em Streamlit |
| Velocidade | Espera por página limitada, validação rápida, tempo de cada etapa no log |
| Seletor único e rótulos | Fim do "digitar no rótulo"; campos sem id não somem; anúncios bloqueados |
| Submenus | Itens escondidos no hover mapeados e abertos automaticamente |
| Login | `${LOGIN}`/`${SENHA}` usam as credenciais do escopo; aspas removidas |
| Componentes difíceis | Abas, select2, multiselect, iframes (inclusive aninhados), alertas e navegação automática |
| Três frameworks | Playwright (pytest) e Cypress gerados do mesmo plano; troca sem chamar a IA |
| Novo visual | Ícone de robô, tema claro/escuro, botões Novo, Salvar e Apagar |
| Relatórios | `relatorio.html` e `execucao.log` iguais para os três frameworks |
| Massa pela interface | Tabela Campo/Valor no passo 1, salva em `config/massa.yaml` (fora do Git); a IA recebe só o formato dos dados, e variáveis podem ir dentro de textos (`Hello ${NOME}`) |
| Velocidade ao rodar | Pausa entre ações com o navegador visível, nos três frameworks (`slowMo` no Robot e no Playwright, `--env SLOWMO` no Cypress) |
| Fases 1 e 2 | Código reorganizado em núcleo e modalidades; histórico em SQLite, fila em segundo plano, senhas no cofre local, tokens da IA na tela |
| API REST (Fase 3) | Testes de API a partir do OpenAPI/Swagger em Robot e pytest, com trava de ambiente de teste e checagem opcional com Schemathesis; senhas e tokens retirados também do `output.xml`/`log.html` do Robot |
| OrangeHRM | Seletores por texto visível exato (`:text-is`), só elementos visíveis; menus dropdown (como o do usuário) mapeados ao clicar; login espera a tela de login sumir (até 20s) e o Robot insiste nas verificações por até 10s |
| Mobile Android (Fase 4) | Testes de app Android pelo Appium (emulador ou celular) em Robot e pytest: exploração das telas com prints, login, caminhos até telas que dependem de estado, navegação entre telas posta pelo código; o Web Testaí liga o emulador e sobe o Appium sozinho |

---

## 19. Tecnologias

| Tecnologia | Versão | Uso |
|------------|--------|-----|
| Python | 3.10+ | Linguagem principal |
| Playwright | 1.44+ | Login, mapeamento e testes Playwright |
| Robot Framework + Browser Library | 7.0+ / 18.0+ | Testes Robot |
| pytest | 8.0+ | Execução dos testes Playwright e de API |
| RequestsLibrary, httpx, jsonschema | 0.9+ / 0.27+ / 4.0+ | Testes de API (Robot, pytest e conferência do contrato) |
| Schemathesis | 4+ (opcional) | Checagem extra de contrato da API |
| Cypress | 13+ (opcional) | Execução dos testes Cypress |
| Google Gemini (3.5 Flash por padrão) | — | Planejamento dos cenários (JSON com schema) |
| Appium + UiAutomator2, AppiumLibrary, Appium-Python-Client | 2+ / 3.0+ / 4.0+ | Testes de app Android (opcional) |
| Streamlit | 1.40+ | Interface web |
| PyYAML, BeautifulSoup4, Rich | — | Escopo, fallback de HTML, saída no terminal |

---

## Licença

MIT
