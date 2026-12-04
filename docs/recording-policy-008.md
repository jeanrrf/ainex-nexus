# Política de gravação de áudio — Missão 008

## Escopo

Esta política aplica-se à prova de conceito da AINEX NEXUS (Missão 008), ambiente local-first executado em `127.0.0.1:7860`, sem uso de credenciais, sem nuvem e sem terceiros.

## Princípios

- **Local-first:** todo o processamento de áudio ocorre localmente; nenhum áudio bruto sai da máquina do usuário.
- **Consentimento explícito:** o microfone só é ativado após o usuário clicar em "Iniciar conversa". O áudio de saída (AINEX) só é reproduzido quando o toggle "Áudio da AINEX" está habilitado.
- **Não armazenamento de áudio bruto:** nenhuma gravação de áudio, transcrição identificável ou dado pessoal é persistida em disco, banco de memória ou logs.
- **Sem nuvem/terceiros:** não há envio de áudio para provedores externos. A inferência de voz (Parakeet/Nemotron/Magpie) é executada via NVIDIA com `NVIDIA_API_KEY` restrita ao ambiente do processo backend, nunca exposta ao frontend nem registrada.

## Controles implementados

1. **Permissão de microfone:** solicitada pelo navegador ao iniciar a sessão WebRTC (`enableMic(true)`). Não há captura silenciosa.
2. **Toggle de áudio da AINEX:** controla `audioEl.muted` e reprodução do elemento `<audio id="bot-audio">`; padrão desligado até o usuário permitir.
3. **Persistência apenas de preferências de dispositivo:** `localStorage` armazena `ainex.micDeviceId` e `ainex.speakerDeviceId` (IDs de dispositivo de áudio, nunca conteúdo de áudio).
4. **Memória sem áudio:** o Memory Core (SQLite) armazena apenas metadados textuais de memória (categoria, conteúdo, confiança, origem, estado). Nenhum áudio bruto.

## O que não é feito (fora do escopo desta missão)

- Gravação persistente de sessões de voz.
- Transcrição armazenada em banco de dados.
- Envio de áudio para serviços externos.
- Uso de áudio para treinamento ou fine-tuning de modelos.

## Revisão

Esta política deve ser revisada antes de qualquer ativação de gravação persistente, envio de áudio para nuvem ou integração com provedores de voz terceiros.
