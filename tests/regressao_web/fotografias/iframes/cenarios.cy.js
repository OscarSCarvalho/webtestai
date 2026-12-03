// Gerado pelo WebTestAI a partir de plano.json — Cypress
// Objetivo: componentes dificeis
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

describe("WebTestAI — componentes dificeis", () => {
  beforeEach(() => {
    cy.intercept({ hostname: /(^|\.)(googlesyndication\.com|doubleclick\.net|googleadservices\.com|adservice\.google\.com|googletagservices\.com|fundingchoicesmessages\.google\.com|google\-analytics\.com|amazon\-adsystem\.com|adnxs\.com|taboola\.com|outbrain\.com|criteo\.com|criteo\.net|pubmatic\.com|rubiconproject\.com|media\.net|moatads\.com)$/ }, { statusCode: 204, body: '' })  // bloqueia anúncios
    cy.viewport(1366, 768)
    cy.visit(URL)
  })

  it("Digitar no Single Iframe", () => {
    // single
    cy.visit("{BASE}/Frames.html")
    cy.get("a[href=\"#Single\"]").click()
    cy.get("#singleframe").its('0.contentDocument.body').should('not.be.empty').then(cy.wrap).find("section > div > div > div > input").clear().type("Oscar", { parseSpecialCharSequences: false })
    cy.get("#singleframe").its('0.contentDocument.body').should('not.be.empty').then(cy.wrap).find("section > div > div > div > input").should('have.value', "Oscar")
  })

  it("Digitar no Iframe Aninhado", () => {
    // nested
    cy.visit("{BASE}/Frames.html")
    cy.get("a[href=\"#Multiple\"]").click()
    cy.get("#Multiple > iframe").its('0.contentDocument.body').should('not.be.empty').then(cy.wrap).find("section > div > div > iframe").its('0.contentDocument.body').should('not.be.empty').then(cy.wrap).find("section > div > div > div > input").clear().type("Oscar", { parseSpecialCharSequences: false })
    cy.get("#Multiple > iframe").its('0.contentDocument.body').should('not.be.empty').then(cy.wrap).find("section > div > div > iframe").its('0.contentDocument.body').should('not.be.empty').then(cy.wrap).find("section > div > div > div > input").should('have.value', "Oscar")
  })
})
