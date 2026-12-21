# Instalação do Legal Monitor (guia simples para o escritório)

Este guia foi escrito para quem **não é de tecnologia**. Pense no Legal Monitor
como um **caderno de controle digital** do escritório: ele guarda clientes,
publicações e possíveis prazos num arquivo só (o "banco de dados"), e agora
tem uma **portaria com login** na frente — cada pessoa entra com o próprio
usuário e senha, e o sistema anota quem fez o quê.

## O que você precisa

- Um computador com **Python 3.11 ou mais novo** instalado
  (baixe em [python.org](https://www.python.org/downloads/); no Windows,
  marque a opção *"Add Python to PATH"* durante a instalação).
- A pasta do projeto no computador.

> Analogia: o Python é o "motor", o Legal Monitor é o "carro". Sem o motor,
> o carro não anda — mas você só instala o motor uma vez.

## Passo a passo (primeira vez)

Abra o terminal na pasta do projeto (no Windows: clique com o botão direito
na pasta → *Abrir no Terminal*; no Mac/Linux: abra o Terminal e use `cd`
para entrar na pasta) e rode, um de cada vez:

```bash
python -m venv .venv
```

Isso cria uma "caixa de ferramentas" só deste projeto (a pasta `.venv`).

Ative a caixa:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Mac/Linux
source .venv/bin/activate
```

Instale as peças que o sistema usa:

```bash
pip install -r requirements.txt
```

## Ligando o sistema (toda vez)

```bash
streamlit run app.py
```

Abra no navegador: **http://localhost:8501**

Para desligar, volte ao terminal e aperte **Ctrl+C**.

## Primeira entrada: criando o administrador

Na primeira vez, o sistema pede para criar a conta do **administrador** —
pense nele como o **síndico do prédio**: é quem cadastra os outros usuários,
mexe nas configurações sensíveis e faz backup. Escolha um nome de usuário
(ex.: `maria.silva`) e uma senha longa (uma frase que só você sabe funciona
bem). **Guarde essa senha em local seguro** — ela não fica escrita em nenhum
lugar do sistema, então não há como "consultar" depois.

> Alternativa para quem instala em vários computadores: antes da primeira
> execução, copie `.env.example` para `.env` e preencha
> `LEGAL_MONITOR_ADMIN_USERNAME` e `LEGAL_MONITOR_ADMIN_PASSWORD`. A conta é
> criada sozinha na primeira abertura. Depois disso, apague a senha do `.env`.

## Cadastrando a equipe

Logado como administrador, vá em **Configurações → Usuários → Cadastrar novo
usuário**. Cada pessoa recebe:

- **Usuário** (papel comum): usa o sistema no dia a dia — clientes,
  publicações, triagem, prazos, relatórios.
- **Administrador**: além disso, gerencia usuários, regras de classificação,
  backup e dados de demonstração. Dê esse papel só a quem realmente precisa.

Cada um troca a própria senha em **Configurações → Minha senha**. Se alguém
esquecer a senha, o administrador redefine em **Configurações → Usuários →
Redefinir senha** e avisa a pessoa por um canal seguro.

Regras da portaria:

- **5 senhas erradas seguidas** bloqueiam a conta por **15 minutos**
  (dificulta alguém tentando adivinhar senhas).
- Ficou **2 horas sem usar**? A sessão expira e pede login de novo.
- Saiu da mesa? Clique em **Sair (logout)** no menu lateral.

## Backup: a fotocópia do caderno

O backup é uma **cópia completa e conferida** de tudo. Faça com frequência
(ex.: toda sexta-feira, ou antes de mexer em algo importante):

- Pela tela: **Configurações → Backup do banco de dados → Criar backup agora**
  (depois clique em **Baixar** para guardar a cópia onde quiser).
- Pelo terminal: `python scripts/backup.py criar`

**Guarde uma cópia fora deste computador** (nuvem do escritório ou pendrive
guardado com segurança). Backup só no mesmo disco não protege se o
computador quebrar ou for roubado. Trate o arquivo de backup como trataria
os processos em papel: ele contém os dados dos clientes.

### Restaurando um backup

1. Pare o sistema (Ctrl+C no terminal).
2. Rode: `python scripts/backup.py restaurar backups/<nome-do-arquivo>.db`
3. Digite `RESTAURAR` para confirmar.
4. Ligue o sistema de novo: `streamlit run app.py`

Antes de trocar, o sistema guarda automaticamente uma cópia de segurança do
banco atual — se restaurar o arquivo errado, dá para voltar.

## Quer só conhecer, sem compromisso? Modo demonstração

```bash
# Windows (PowerShell)
$env:LEGAL_MONITOR_DEMO_MODE="true"; streamlit run app.py
# Mac/Linux
LEGAL_MONITOR_DEMO_MODE=true streamlit run app.py
```

O sistema carrega **dados fictícios** e aceita o login público
**usuário `demo`, senha `demo1234`** (papel comum, sem acesso à
administração). ⚠️ **Nunca ligue o modo demonstração num banco com dados
reais**: qualquer pessoa que saiba essa senha pública conseguiria entrar.

## Problemas comuns

| Problema | O que fazer |
|---|---|
| "python não é reconhecido" | Reinstale o Python marcando *Add Python to PATH* (Windows). |
| Esqueci a senha de administrador | Outro administrador redefine em Configurações → Usuários. Se só havia um, restaure um backup de quando você sabia a senha — por isso o backup importa. |
| Conta bloqueada | Espere 15 minutos ou peça a um administrador para redefinir a senha (isso desbloqueia). |
| A página não abre | Confira se o terminal continua rodando `streamlit run app.py` e se o endereço é http://localhost:8501. |
| Quero começar do zero | Pare o sistema, faça um backup, apague `data/legal_monitor.db` e ligue de novo (ele pede um novo administrador). |

## Segurança no dia a dia (resumo honesto)

- O login protege o **acesso pela tela**. Quem tiver acesso físico ao arquivo
  do banco (`data/legal_monitor.db`) ou aos backups consegue ler os dados —
  proteja o computador com senha, mantenha o disco criptografado (BitLocker
  no Windows, FileVault no Mac) e guarde backups em local seguro.
- Não compartilhe usuários: uma conta por pessoa é o que faz o histórico
  ("quem fez o quê") valer alguma coisa.
- Veja também [PRIVACIDADE.md](PRIVACIDADE.md) e [TERMOS.md](TERMOS.md).
