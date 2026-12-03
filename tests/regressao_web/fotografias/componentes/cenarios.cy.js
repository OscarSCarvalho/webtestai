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

  it("Selecionar Skill Java", () => {
    // skills
    cy.get("[id=\"Skills\"]").select("Java", { force: true })
    cy.get("[id=\"Skills\"]").find('option:selected').invoke('text').invoke('trim').should('eq', "Java")
  })

  it("Escolher Pais India", () => {
    // pais
    cy.get("span.select2-selection.select2-selection--single").click()
    cy.get("li:visible").filter((i, el) => new RegExp("^\\s*India\\s*$").test(textoVisivel(el))).first().click()
    cy.get('body').should('contain.text', "India")
  })

  it("Escolher Idioma English", () => {
    // idioma
    cy.get("[id=\"msdd\"]").click()
    cy.get("a:visible").filter((i, el) => new RegExp("^\\s*English\\s*$").test(textoVisivel(el))).first().click()
    cy.get('body').should('contain.text', "English")
  })

  it("Alerta Com OK", () => {
    // alert
    cy.visit("{BASE}/Alerts.html")
    cy.on('window:alert', () => true)
    cy.on('window:confirm', () => true)
    cy.get("button.btn.btn-danger").click()
    cy.url().should('include', "Alerts")
  })

  it("Alerta Com Texto", () => {
    // prompt
    cy.visit("{BASE}/Alerts.html")
    cy.on('window:alert', () => true)
    cy.on('window:confirm', () => true)
    cy.window().then((w) => cy.stub(w, 'prompt').returns("Oscar"))
    cy.get("a[href=\"#Textbox\"]").click()
    cy.get("button.btn.btn-info").click()
    cy.get('body').should('contain.text', "Hello Oscar")
  })

  it("Confirm Cancelar", () => {
    // confirm
    cy.visit("{BASE}/Alerts.html")
    cy.on('window:confirm', () => false)
    cy.window().then((w) => cy.stub(w, 'prompt').returns(null))
    cy.get("a[href=\"#CancelTab\"]").click()
    cy.get("button.btn.btn-primary").click()
    cy.get('body').should('contain.text', "You Pressed Cancel")
  })

  it("Digitar No Iframe", () => {
    // iframe
    cy.visit("{BASE}/Frames.html")
    cy.get("#singleframe").its('0.contentDocument.body').should('not.be.empty').then(cy.wrap).find("section > div > div > div > input").clear().type("Oscar", { parseSpecialCharSequences: false })
    cy.get("#singleframe").its('0.contentDocument.body').should('not.be.empty').then(cy.wrap).find("section > div > div > div > input").should('have.value', "Oscar")
  })
})
