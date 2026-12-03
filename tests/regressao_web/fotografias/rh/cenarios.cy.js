// Gerado pelo WebTestAI a partir de plano.json — Cypress
// Objetivo: RH
// Rodar: npx cypress run --spec cypress/e2e/cenarios.cy.js

const URL = "{BASE}/login.html"
const DADOS = {
  "login": "Admin",
  "senha": Cypress.env("WEBTESTAI_LOGIN_SENHA") || "",
  "empresa": "Athos Tecnologia",
  "cnpj": "62.055.397/0001-76",
  "nome": "Oscar",
  "sobrenome": "Carvalho",
  "cpf": "137.208.120-81",
  "endereco": "Rua Amaixeiras, 621",
  "cep": "06700-000",
  "email": "teste@athostecnologia.com.br",
  "email_corporativo": "contato@athostecnologia.com.br",
  "celular": "11941313160",
  "sexo": "Masculino",
  "valor": "100,00",
  "estado": "SP",
  "cidade": "Cotia"
}
const LOGIN = {
  "url": "{BASE}/login.html",
  "usuario": "Admin",
  "senha": Cypress.env("WEBTESTAI_LOGIN_SENHA") || ""
}

function login() {
  cy.visit(LOGIN.url)
  cy.get("input[name=\"username\"]").clear().type(LOGIN.usuario, { log: false })
  cy.get("input[name=\"password\"]").clear().type(LOGIN.senha + '{enter}', { log: false })
  cy.get("input[name=\"password\"]", { timeout: 20000 }).should('not.exist')  // login terminou
}

// Pausa entre ações para acompanhar no navegador (cypress run --env SLOWMO=800)
const SLOWMO = Number(Cypress.env('SLOWMO') || 0)
if (SLOWMO) {
  for (const cmd of ['visit', 'click', 'type', 'clear', 'check', 'uncheck', 'select', 'trigger']) {
    Cypress.Commands.overwrite(cmd, (original, ...args) => {
      const res = original(...args)
      return new Promise((resolve) => setTimeout(() => resolve(res), SLOWMO))
    })
  }
}

// Erros de JavaScript do próprio site não devem derrubar o teste
Cypress.on('uncaught:exception', () => false)

// Texto que a pessoa vê: ignora partes escondidas por CSS (ex: contador oculto ao lado do nome)
const textoVisivel = (el) => Array.from(el.childNodes).map((n) => {
  if (n.nodeType === 3) return n.textContent
  if (n.nodeType !== 1) return ''
  const st = n.ownerDocument.defaultView.getComputedStyle(n)
  return st.display === 'none' || st.visibility === 'hidden' ? '' : textoVisivel(n)
}).join('')

describe("WebTestAI — RH", () => {
  beforeEach(() => {
    cy.intercept({ hostname: /(^|\.)(googlesyndication\.com|doubleclick\.net|googleadservices\.com|adservice\.google\.com|googletagservices\.com|fundingchoicesmessages\.google\.com|google\-analytics\.com|amazon\-adsystem\.com|adnxs\.com|taboola\.com|outbrain\.com|criteo\.com|criteo\.net|pubmatic\.com|rubiconproject\.com|media\.net|moatads\.com)$/ }, { statusCode: 204, body: '' })  // bloqueia anúncios
    cy.viewport(1366, 768)
    cy.visit(URL)
  })

  it("Adicionar funcionario com sucesso", () => {
    // add
    login()
    cy.get("a[href=\"pim.html\"]").click()
    cy.get("button:visible").filter((i, el) => new RegExp("^\\s*Add\\s*$").test(textoVisivel(el))).first().click()
    cy.get("input[name=\"firstName\"]").clear().type("Teste", { parseSpecialCharSequences: false })
    cy.get("input[name=\"lastName\"]").clear().type("Automacao", { parseSpecialCharSequences: false })
    cy.get("button[type=\"submit\"]").click()
    cy.url().should('include', "viewPersonalDetails")
  })

  it("Adicionar funcionario sem First Name", () => {
    // neg
    login()
    cy.get("a[href=\"pim.html\"]").click()
    cy.get("button:visible").filter((i, el) => new RegExp("^\\s*Add\\s*$").test(textoVisivel(el))).first().click()
    cy.get("button[type=\"submit\"]").click()
    cy.get('body').should('contain.text', "Required")
  })

  it("Logout do sistema", () => {
    // logout
    login()
    cy.get("span.oxd-userdropdown-tab").click()
    cy.get("a[href=\"login.html\"]").click()
    cy.url().should('include', "login")
  })
})
