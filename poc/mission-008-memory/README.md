# AINEX NEXUS — Memory Core

Missão 008: camada de memória persistente e inteligente para a AINEX NEXUS.

## Arquitetura

- **Banco de dados:** SQLite local em `data/ainex_memory.db`
- **Migrations:** `migrations/001_create_memories.sql` (versão 1)
- **Camada de dados:** `memory_store.py` com adaptador intercambiável (`MemoryAdapter`)
- **API REST:** rotas montadas no `bot.py` sob `/memories`
- **Interface:** aba "Memória" na UI em `/ainex/` (Missão 007)
- **Recuperação:** SQLite FTS5 (busca textual), preparada para embeddings futuros

## Categorias de memória

| Categoria | Descrição |
|---|---|
| `personal` | Preferências, informações autorizadas sobre o usuário, forma de comunicação |
| `project` | Projetos, tecnologias, decisões arquiteturais, estado, pendências |
| `episodic` | Acontecimentos relevantes, conversas importantes, decisões tomadas |
| `operational` | Soluções aprovadas, problemas conhecidos, correções, lições aprendidas |

## Estados de memória

| Estado | Significado |
|---|---|
| `candidate` | Proposta para aprovação |
| `approved` | Aprovada e ativa para recuperação |
| `deprecated` | Substituída por informação mais recente |
| `excluded` | Removida pelo usuário (não é recuperada) |

## Metadados por memória

`id`, `category`, `scope`, `content`, `source`, `confidence`, `relevance`, `state`, `created_at`, `updated_at`

## Política de gravação

- Memórias explicitamente solicitadas pelo usuário podem ser registradas
- Conhecimentos estáveis podem ser propostos para aprovação (estado `candidate`)
- Não armazenar credenciais, tokens ou senhas
- Não persistir informações sensíveis sem autorização explícita
- Permitir corrigir e substituir informações antigas
- Uma hipótese nunca vira fato: origem e confiança são preservadas

## Recuperação

Busca por categoria, palavras-chave, projeto, relevância, recência e confiança.
O volume de contexto enviado ao LLM é controlado para não prejudicar a latência.

## Segurança

- Banco local protegido por permissões do sistema de arquivos
- Não expor a base diretamente ao navegador
- Não incluir credenciais nos logs
- Validação de dados de entrada; prevenção de SQL injection via parâmetros parametrizados

## Segurança de execução

Nenhum áudio ou transcrição é gravado. Os testes usam dados sintéticos.
