"""
Modalidade Mobile (Fase 4): app nativo Android pelo Appium (UiAutomator2).

aparelho.py   Appium, aparelho e capabilities (o mesmo para mapear e para rodar)
tela.py       lê o XML da tela: elementos visíveis, localizador único, assinatura da tela
mapeador.py   abre o app, explora as telas a partir da inicial e faz o login do escopo
catalogo.py   ações permitidas, instruções e schema da IA
validador.py  descarta o que a IA inventou e põe a navegação entre telas
geradores/    Robot Framework (AppiumLibrary) e pytest (Appium-Python-Client)
motor.py      valida e executa os testes

iOS: a plataforma é um dado do perfil do aparelho; não há execução iOS (decisão D8).
"""
