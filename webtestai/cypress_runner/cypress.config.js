// Usado pelo WebTestAI para rodar os testes Cypress gerados (cypress/e2e/cenarios.cy.js)
const { defineConfig } = require('cypress')

module.exports = defineConfig({
  e2e: {
    specPattern: 'cypress/e2e/**/*.cy.js',
    supportFile: false,
    video: false,
    chromeWebSecurity: false,   // permite iframes de outra origem
    defaultCommandTimeout: 10000,
  },
})
