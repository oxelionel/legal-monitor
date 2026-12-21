# Privacidade e proteção de dados (LGPD)

> Documento proporcional ao estado atual do projeto: um sistema que roda
> **localmente**, no computador/servidor de quem o instala, sem enviar dados
> para nenhum serviço externo. Ele **não substitui** a avaliação jurídica do
> escritório que for usar o sistema com dados reais, e o projeto não passou
> por auditoria formal de conformidade com a LGPD (Lei nº 13.709/2018).

## Quais dados o sistema guarda

| Categoria | Exemplos | Para quê |
|---|---|---|
| Clientes monitorados | nome, nome fantasia, CPF/CNPJ, e-mail, telefone, responsável, área jurídica, palavras-chave, observações | Identificar publicações relevantes para cada cliente |
| Publicações | título, órgão, fonte, número, data, texto integral, link | Triagem e comprovação do que foi analisado |
| Correspondências e triagem | pontuação, justificativa, status, observações do analista | Decisão humana registrada e auditável |
| Possíveis prazos | descrição, datas, natureza da data, responsável, validação | Controle de obrigações (sempre com validação profissional) |
| Usuários do sistema | nome, login, papel, **hash da senha** (nunca a senha em si), último login, tentativas de login | Controle de acesso e auditoria |
| Histórico/auditoria | quem fez o quê, quando, incluindo logins e tentativas com senha errada | Rastreabilidade |

Dados de demonstração são **fictícios** e identificados com o selo DEMO.

## Quem é responsável pelo quê (papéis da LGPD)

- **Controlador**: o escritório/departamento jurídico que instala o sistema e
  decide quais clientes monitorar e por quanto tempo guardar os dados. É ele
  quem responde perante titulares e a ANPD.
- **Operador**: quem trata os dados em nome do controlador (ex.: a equipe
  interna que usa o sistema; um fornecedor de hospedagem, se um dia o
  sistema for hospedado fora). Nesta versão local, **não há operador
  externo**: nenhum dado sai do computador onde o sistema roda.
- O autor do projeto, ao apenas disponibilizar o código, não acessa nem
  trata os dados de quem instala.

## Como os dados são protegidos hoje

- **Login individual** com senha guardada apenas como hash forte (scrypt com
  sal aleatório); bloqueio temporário após tentativas erradas; sessão com
  expiração por inatividade.
- **Papéis**: só administradores gerenciam usuários, regras, backup e dados
  de demonstração.
- **Auditoria** de cadastros, alterações, exclusões, triagens, logins e
  tentativas de acesso, sempre com o usuário responsável.
- **Backup** consistente e conferido, com restauração validada.
- Sem rastreadores, sem telemetria, sem chamadas a serviços externos nesta
  versão. A classificação é por **regras locais**, sem IA externa — nenhum
  texto de publicação é enviado para fora.

## Limites honestos (o que ainda NÃO existe)

- O arquivo do banco (SQLite) e os backups **não são criptografados pelo
  sistema**: quem tiver acesso ao arquivo lê os dados. Use criptografia de
  disco do sistema operacional e controle de acesso físico/lógico ao
  computador e aos backups.
- Não há recuperação de senha por e-mail, segundo fator (2FA) nem login
  federado (Google/Microsoft).
- Não há registro de consentimento nem telas de direitos do titular: o
  atendimento a pedidos de titulares é feito pelo controlador usando as
  funções abaixo.
- Integrações futuras (INLABS/Diário Oficial, DataJud) **não estão ativas**;
  quando forem ligadas, exigirão credencial oficial do escritório e nova
  avaliação de privacidade, pois passarão a importar dados de fontes
  oficiais.

## Direitos do titular: o que dá para fazer hoje

- **Acesso/exportação**: relatórios em CSV/PDF (módulo Relatórios) e
  exportação do histórico (Histórico e auditoria) permitem entregar ao
  titular o que existe sobre ele; o backup completo pode ser gerado por um
  administrador.
- **Correção**: edição dos cadastros pela interface, com registro em
  auditoria.
- **Exclusão**: exclusão de clientes, publicações e prazos pela interface.
  Atenção: registros de auditoria sobre a exclusão permanecem (é a prova de
  que ela aconteceu) e backups antigos continuam contendo os dados até
  serem descartados — a política de retenção abaixo deve cuidar disso.
- **Retenção**: defina por quanto tempo guardar publicações, triagens,
  auditoria e backups, conforme a necessidade do escritório e obrigações
  legais/contratuais; apague o que passar do prazo, incluindo backups.

## Recomendações para quem for usar com dados reais

1. Uma conta por pessoa; papel de administrador só para quem precisa.
2. Senhas longas e únicas; computador com senha e disco criptografado.
3. Backup frequente, com cópia fora do computador, em local com acesso
   controlado — e teste a restauração de vez em quando.
4. Nunca ative o modo demonstração (conta pública `demo`) num banco com
   dados reais.
5. Registre a base legal do monitoramento de cada cliente e revise este
   documento com o jurídico do escritório antes de operar.
