// Gerado pelo WebTestAI a partir de plano.json — Cypress
// Objetivo: teste
// Rodar: npx cypress run --spec cypress/e2e/cenarios.cy.js

const URL = "{BASE}/Register.html"
const DADOS = {
  "login": "oscar.carvalho",
  "senha": "Teste@1234",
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

describe("WebTestAI — teste", () => {
  beforeEach(() => {
    cy.intercept({ hostname: /(^|\.)(googlesyndication\.com|doubleclick\.net|googleadservices\.com|adservice\.google\.com|googletagservices\.com|fundingchoicesmessages\.google\.com|google\-analytics\.com|amazon\-adsystem\.com|adnxs\.com|taboola\.com|outbrain\.com|criteo\.com|criteo\.net|pubmatic\.com|rubiconproject\.com|media\.net|moatads\.com)$/ }, { statusCode: 204, body: '' })  // bloqueia anúncios
    cy.viewport(1366, 768)
    cy.visit(URL)
  })

  it("Cadastro com campos obrigatorios", () => {
    // válido
    cy.get("input[placeholder=\"First Name\"]").clear().type(DADOS.nome, { parseSpecialCharSequences: false })
    cy.get("input[placeholder=\"Last Name\"]").clear().type(DADOS.sobrenome, { parseSpecialCharSequences: false })
    cy.get("textarea[ng-model=\"Adress\"]").clear().type(DADOS.endereco, { parseSpecialCharSequences: false })
    cy.get("input[ng-model=\"EmailAdress\"]").clear().type(DADOS.email, { parseSpecialCharSequences: false })
    cy.get("input[ng-model=\"Phone\"]").clear().type("1194131316", { parseSpecialCharSequences: false })
    cy.get("input[name=\"radiooptions\"][value=\"Male\"]").click()
    cy.get("[id=\"submitbtn\"]").click()
    cy.get('body').should('contain.text', "Enviado")
  })

  it("Cadastro com email invalido", () => {
    // negativo
    cy.get("input[placeholder=\"First Name\"]").clear().type("Oscar", { parseSpecialCharSequences: false })
    cy.get("input[ng-model=\"EmailAdress\"]").clear().type("email-invalido", { parseSpecialCharSequences: false })
    cy.get("[id=\"submitbtn\"]").click()
    cy.url().should('include', "Register")
    cy.get("[id=\"submitbtn\"]").should('be.visible')
  })

  it("Marcar hobbies e data de nascimento", () => {
    // hobbies
    cy.get("[id=\"checkbox1\"]").check()
    cy.get("[id=\"checkbox2\"]").check()
    cy.get("[id=\"monthbox\"]").select("January", { force: true })
    cy.get("[id=\"checkbox1\"]").should('be.checked')
    cy.get("[id=\"checkbox2\"]").should('be.checked')
  })

  it("Limpar campos com Refresh", () => {
    // refresh
    cy.get("input[placeholder=\"First Name\"]").clear().type("Oscar", { parseSpecialCharSequences: false })
    cy.get("input[ng-model=\"EmailAdress\"]").clear().type(DADOS.email, { parseSpecialCharSequences: false })
    cy.get("[id=\"Button1\"]").click()
    cy.get("input[placeholder=\"First Name\"]").should('have.value', "")
    cy.get("input[ng-model=\"EmailAdress\"]").should('have.value', "")
  })

  it("Navegar para WebTable", () => {
    // menu
    cy.get("a[href=\"WebTable.html\"]").click()
    cy.url().should('include', "WebTable.html")
  })

  it("Navegar para Windows via SwitchTo", () => {
    // submenu
    cy.get("a[href=\"SwitchTo.html\"]").trigger('mouseover')
    cy.get("a[href=\"Windows.html\"]").click({ force: true })
    cy.url().should('include', "Windows.html")
  })
})
