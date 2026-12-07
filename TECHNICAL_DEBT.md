# Limitações técnicas vigentes

## P1 — Cancelamento de handlers Python não é forçado

**Estado:** conhecido e documentado.

`AgentRuntime` executa handlers em um pool limitado de quatro threads para não bloquear o event loop. Ao exceder o timeout, sinaliza o `CancellationToken`, responde com `ExecutionTimeoutError` e audita `timeout_pending`. Um handler que respeita o token pode encerrar seu próprio trabalho; Python não oferece encerramento seguro de threads. O callback acompanha o futuro da thread mesmo se o loop asyncio fechar e valida a saída tardia antes de auditá-la. A aplicação não afirma que uma operação pendente foi cancelada nem possui encerramento forçado isolado.

**Próximo passo:** antes de registrar capacidades sensíveis ou destrutivas, executar handlers em subprocesso isolado com protocolo de cancelamento/encerramento e limites de recursos.

## P2 — Isolamento limitado contra processos locais do mesmo usuário

**Estado:** token de sessão implementado; isolamento forte ainda não demonstrado.

O Tauri gera um token aleatório por sessão, passa-o ao processo backend, mantém sua cópia no estado nativo e envia o cabeçalho nas requisições proxied. O backend exige o token em todas as rotas, além das verificações de host/origem; portanto, chamadas locais sem token são rejeitadas. Isso não deve ser tratado como uma fronteira forte contra um processo local comprometido sob a mesma conta Windows, nem como substituto para uma análise de armazenamento, observabilidade e ciclo de vida do token.

**Próximo passo:** documentar o modelo de ameaça local e verificar os canais de exposição do token no Windows antes de registrar capacidades sensíveis ou expor novas rotas.

## P3 — Runtime de capacidades ainda não conectado ao planejador de conversa

**Estado:** intencional nesta missão.

O Capability Registry contém somente `memory.search`; a pipeline do modelo não despacha pedidos ao `AgentRuntime`. AINEX não deve afirmar que executou ferramentas com base apenas na geração de texto. A integração do planejador depende da futura interface de aprovações e de revisão de segurança.

## P4 — Chunk do frontend acima do limite recomendado pelo Vite

**Estado:** build funcional com aviso.

O bundle JavaScript principal excede 500 kB minificado, em parte pelo renderizador Three.js. O build atual termina corretamente; divisão de código pode reduzir o carregamento inicial sem alterar a esfera.

## P5 — Build nativo do Tauri depende do ambiente Rust/Windows

**Estado:** validação registrada no relatório R2.

Compilar o frontend não comprova o empacotamento final. A compilação Tauri requer toolchain Rust e dependências de sistema adequadas no host.
