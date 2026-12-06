# Limitações técnicas vigentes

## P1 — Cancelamento de handlers Python não é forçado

**Estado:** conhecido e documentado.

`AgentRuntime` executa handlers em um pool limitado de quatro threads para não bloquear o event loop. Ao exceder o timeout, sinaliza o `CancellationToken`, responde com `ExecutionTimeoutError` e audita `timeout_pending`. Um handler que respeita o token pode encerrar seu próprio trabalho; Python não oferece encerramento seguro de threads. O callback acompanha o futuro da thread mesmo se o loop asyncio fechar e valida a saída tardia antes de auditá-la. A aplicação não afirma que uma operação pendente foi cancelada nem possui encerramento forçado isolado.

**Próximo passo:** antes de registrar capacidades sensíveis ou destrutivas, executar handlers em subprocesso isolado com protocolo de cancelamento/encerramento e limites de recursos.

## P2 — API local sem autenticação entre processos

**Estado:** risco remanescente.

O backend escuta apenas em loopback, valida hosts locais e restringe CORS/origens de mutações. Isso reduz acesso remoto e de páginas externas, mas processos locais podem chamar as rotas sem um token de sessão. Não usar a API para dados/ações sensíveis até estabelecer autenticação vinculada ao ciclo de vida do desktop.

## P3 — Runtime de capacidades ainda não conectado ao planejador de conversa

**Estado:** intencional nesta missão.

O Capability Registry contém somente `memory.search`; a pipeline do modelo não despacha pedidos ao `AgentRuntime`. AINEX não deve afirmar que executou ferramentas com base apenas na geração de texto. A integração do planejador depende da futura interface de aprovações e de revisão de segurança.

## P4 — Chunk do frontend acima do limite recomendado pelo Vite

**Estado:** build funcional com aviso.

O bundle JavaScript principal excede 500 kB minificado, em parte pelo renderizador Three.js. O build atual termina corretamente; divisão de código pode reduzir o carregamento inicial sem alterar a esfera.

## P5 — Build nativo do Tauri depende do ambiente Rust/Windows

**Estado:** validação registrada no relatório R2.

Compilar o frontend não comprova o empacotamento final. A compilação Tauri requer toolchain Rust e dependências de sistema adequadas no host.
