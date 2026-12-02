# Secure Pass

## Resumo do projeto

- O Secure Pass é um gerenciador de senhas desktop para Linux e Windows.
- O aplicativo gera senhas, armazena credenciais localmente e permite consultá-las e copiá-las pela interface.
- As senhas são armazenadas com criptografia, e o cofre é desbloqueado com uma senha mestra.

## Stack principal

- Python 3.11.7 e Tkinter para o aplicativo desktop.
- SQLite, via `sqlite3`, para persistir credenciais e preferências.
- `cryptography` com Fernet e PBKDF2-HMAC-SHA256 para criptografar senhas e derivar a chave a partir da senha mestra.

## Ferramentas

- Git e GitHub para controle de versão e pull requests.
- `venv` e `pip` para criar o ambiente virtual e instalar as dependências de `requirements.txt`.
- `pytest` para executar os testes com `python -m pytest`.
- Bash para os scripts de instalação, execução e empacotamento local.
- Docker, Wine e PyInstaller para gerar o pacote portátil do Windows no Linux com `./build_windows.sh`.
- GitHub Actions, GitHub CLI e GitHub Releases para compilar, testar e publicar o pacote portátil do Windows.

## Fluxo de trabalho com Git

- Alterações diretas, commits e pushes na `main` são proibidos. Faça cada alteração em uma branch de trabalho e integre-a à `main` por pull request.
- Antes de editar arquivos, esteja na `main`, execute `git pull` e, depois que a atualização terminar com sucesso, execute `git checkout -b <nome_da_branch>`.
- Use os prefixos `fix/` para correções, `feat/` para funcionalidades, `chore/` para manutenção e `doc/` para documentação. Exemplo de nome de branch: `doc/atualizar-instalacao`.
- Use commits semânticos no formato `tipo(escopo): descrição`, com escopo opcional. Quando uma tarefa afetar camadas diferentes, faça commits separados por camada, como um para a experiência do usuário e outro para a lógica da aplicação.

## Diretrizes de desenvolvimento

- Prefira funções pequenas, com uma responsabilidade clara e, no máximo, três argumentos.
- Use nomes que expressem a intenção e fluxos simples de acompanhar para que qualquer pessoa consiga ler e entender o código.
- Preserve as fronteiras do projeto. `app.py` inicializa e conecta os componentes, `tabs/` e `styles/` cuidam da interface, `locales/` reúne as traduções, `database/` concentra a persistência e a criptografia em módulos distintos, e `utils/` reúne funções auxiliares.
