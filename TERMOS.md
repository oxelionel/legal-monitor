# Termos de uso

> Termos proporcionais a um projeto de código aberto em evolução. O código é
> distribuído sob a licença MIT (veja [LICENSE](LICENSE)); estes termos
> tratam do **uso do sistema** por quem o instala.

## 1. O que o Legal Monitor é — e o que ele não é

O Legal Monitor é uma **ferramenta de apoio** ao monitoramento de
publicações: ele cruza textos de publicações com os dados dos clientes,
pontua a relevância por **regras transparentes e configuráveis** (sem IA
externa) e organiza a triagem e os possíveis prazos.

Ele **não** é um serviço de clipping oficial, **não** garante que todas as
publicações relevantes serão identificadas e **não** calcula prazos legais.
Classificações, pontuações e datas sugeridas são **indícios** que devem ser
validados por profissional habilitado, considerando a legislação e as regras
do caso concreto. A decisão final — e a responsabilidade por ela — é sempre
do profissional/escritório que usa o sistema.

## 2. Fontes de dados

Nesta versão, as publicações são **cadastradas manualmente** (ou vêm da base
de demonstração fictícia). As integrações com INLABS (Diário Oficial) e
DataJud estão **preparadas, mas não ativas**: dependem de credencial oficial
do próprio escritório junto aos órgãos e de avaliação própria antes do uso.
Cabe a quem usa garantir que tem direito de coletar e tratar os dados que
cadastra, observando a LGPD (veja [PRIVACIDADE.md](PRIVACIDADE.md)).

## 3. Contas e responsabilidades de quem instala

- Cada pessoa deve ter **sua própria conta**; compartilhar login anula a
  auditoria e é responsabilidade de quem instala.
- O administrador é responsável por cadastrar/desativar usuários, guardar a
  própria senha e manter **backups** testados, com cópia fora do computador.
- O modo demonstração (conta pública `demo` e dados fictícios) **não deve**
  ser usado com dados reais.
- Quem instala é responsável pela segurança do computador/servidor onde o
  sistema roda (senha, criptografia de disco, atualizações), pois o banco de
  dados local não é criptografado pelo sistema.

## 4. Disponibilidade e suporte

O projeto é fornecido "como está" (*as is*), sem garantia de funcionamento,
de ausência de erros ou de adequação a uma finalidade específica, nos termos
da licença MIT. Não há suporte comercial nem compromisso de correção em
prazo determinado. Antes de usar em produção com prazos reais, teste com
dados fictícios, valide as regras de classificação com a sua equipe e
mantenha um processo paralelo de conferência até confiar no fluxo.

## 5. Dados e privacidade

O sistema roda localmente e não envia dados a terceiros nesta versão. O
tratamento de dados pessoais é de responsabilidade do escritório que o
instala (controlador, na LGPD), conforme detalhado em
[PRIVACIDADE.md](PRIVACIDADE.md).

## 6. Mudanças

Estes termos podem ser atualizados conforme o projeto evolui; vale a versão
que acompanha o código instalado. Mudanças relevantes devem ser registradas
no histórico do repositório.
