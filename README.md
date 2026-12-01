# Suporte CRD — Tactical RMM Enhanced

Plataforma corporativa completa de **Monitoramento e Gerenciamento Remoto (RMM)** construída sobre o ecossistema Tactical RMM, expandida com engenharia reversa estruturada (**REA — Reverse Engineer Anything**), suporte multi-distribuição Linux, acesso remoto com widget de atendimento ao vivo, gestão de patrimônio/AD e **agente nativo 32-bit para máquinas legadas com Windows XP**.

---

## Arquitetura do Repositório

| Diretório | Tecnologia | Responsabilidade |
| :--- | :--- | :--- |
| **`api/`** | Django + DRF + Channels + Celery + Redis | API REST, WebSockets, controle de overlay/chat ao vivo, auditoria AD, inventário/patrimônio, relatórios e backend do agente XP |
| **`web/`** | Vue 3 + Quasar + TypeScript + Xterm.js | Painel administrativo **Suporte CRD** multi-idioma (PT-BR / EN-US / ES-ES), temas corporativos, Take Control e Controle Remoto HTML5 XP |
| **`rmmagent/`** | Go (Windows 10/11/Server, Linux, macOS) | Agente moderno em tempo real via **NATS + MessagePack** com +18 comandos RPC enterprise |
| **`xp-agent/`** | Go 1.10.8 (Win32 32-bit nativo, TLS 1.2) | Agente legado **`SuporteCRD-XP.exe`** para Windows XP com captura GDI, injeção de entrada Win32, banner nativo e CMD remoto |
| **`natsapi/`** | Go | Microserviço de alta performance para ingestão de check-ins NATS no PostgreSQL |
| **`docs/`** | Markdown / JSON | Guia de implantação/deploy ([`GUIA_IMPLANTACAO_E_TESTES.md`](docs/GUIA_IMPLANTACAO_E_TESTES.md)), Dossiê REA ([`REA_REVERSE_ENGINEERING_DOSSIER.md`](docs/REA_REVERSE_ENGINEERING_DOSSIER.md)) e Ledger de evidências |

---

## Principais Funcionalidades Adicionadas

### 1. Experiência Visual, Performance e Multi-Idioma (`Suporte CRD`)
- **Identidade Corporativa & Temas ([`ThemePaletteSwitcher.vue`](web/src/components/ThemePaletteSwitcher.vue), [`themePalettes.ts`](web/src/utils/themePalettes.ts))**: Interface rebatizada para **Suporte CRD** com 6 paletas claro/escuro sincronizadas entre painel, modais e tela de acesso remoto.
- **Internacionalização 100% PT-BR / EN-US / ES-ES**: Seletor de idioma com bandeiras SVG no cabeçalho e tradução completa em abas, colunas, filtros, auditoria e menus.
- **Painel Executivo & Filtros Rápidos ([`ExecutiveKPIBar.vue`](web/src/components/dashboard/ExecutiveKPIBar.vue))**: Barra de KPIs da frota, contadores dinâmicos por empresa/unidade, badges visuais por cliente/site e filtros rápidos limpos (`Todos`, `Online`, `Offline`, `Vencidos`, `Desconectados`, `Mesh Desativado`, `Fora do AD`).
- **Otimizações de Desempenho**: Eliminação de tempestades de polling, consultas N+1 e transferência desnecessária de payloads WMI/serviços na listagem principal.

### 2. Acesso Remoto Aprimorado, Widget Flutuante & Chat ao Vivo
- **Widget Flutuante `Suporte CRD` na Tela do Usuário ([`suporte_crd_widget.ps1`](api/tacticalrmm/agents/suporte_crd_widget.ps1), [`support_overlay.py`](api/tacticalrmm/agents/support_overlay.py))**:
  - **Standby instantâneo (`< 150 ms`)**: Pré-aquecido invisivelmente ao abrir a aba *Take Control*, aparece instantaneamente ao clicar em **Conectar** e desaparece em `< 1 s` ao clicar em **Desconectar** (sincronização dupla via detecção local de sessão KVM + consulta ao MeshCentral).
  - **6 atalhos rápidos**: `Print`, `Som`, `Chat`, `Pasta`, `Anotar` e `Ocultar` (recolhe para aba lateral discreta), além de cartão da equipe com cronômetro ao vivo, cópia de PC/IP em 1 clique e menu rápido de ferramentas TI (`⚙`).
  - **Anotação Multi-Monitor (`Anotar`)**: Camada WPF cobrindo todo o desktop virtual (`VirtualScreen`), sem clique vazando, com 4 cores, Caneta, Destaque, Borracha, Desfazer (`Ctrl+Z`), Limpar (`C`) e Sair (`ESC`), fechando automaticamente ao desconectar.
- **Chat Bidirecional no Painel do Técnico ([`TakeControl.vue`](web/src/views/TakeControl.vue))**:
  - Gaveta acoplada no canto inferior esquerdo (sem cobrir o widget do usuário), com botão **Minimizar (`—`)** em pílula compacta.
  - **Controle de Notificações (`🔔`/`🔕`)**: Botão de sino acessível na barra superior, no cabeçalho do chat e na pílula minimizada (salvo no navegador), com prévia flutuante clicável de novas mensagens, alerta sonoro suave, contador no título da aba, respostas rápidas e horários no fuso local.
- **Modo Bancos & Estabilidade MeshCentral / NATS**:
  - Ações de pausa temporária ou permanente do **MeshAgent** para compatibilidade com módulos de segurança bancária, categoria **`Mesh Desativado`** com badges persistentes e notas editáveis por máquina/equipe.
  - Recuperação automática de serviços Windows Mesh presos em `StopPending`, retry de ping NATS e ajuste Nginx contra desconexões ociosas de 60s no `/natsws`.

### 3. Agente Nativo para Windows XP (32-bit via Pen Drive)
- **Compatibilidade Real com Windows XP SP1/SP2/SP3 ([`xp-agent/`](xp-agent/README.md))**:
  - Binário Win32 32-bit puro ([`SuporteCRD-XP.exe`](xp-agent/SuporteCRD-XP.exe), ~3,5 MB), compilado com **Go 1.10.8** (`OS_VER=4.0 / SUBSYS_VER=4.0`), importando apenas DLLs nativas do XP (`kernel32.dll`, `ws2_32.dll`, `winmm.dll`) — sem necessidade de `.NET`, Visual C++ ou atualizações de TLS do sistema operacional.
  - **TLS 1.2 embutido em Go puro** com certificados raiz Let's Encrypt `ISRG Root X1` e `ISRG Root X2` embutidos ([`certs.go`](xp-agent/certs.go)), comunicando direto com servidores HTTPS modernos.
- **Gerador de Pacote Pen Drive (`.zip`) ([`InstallXPAgentModal.vue`](web/src/components/modals/agents/InstallXPAgentModal.vue))**:
  - Em **Agentes → `Instalar Agente Windows XP (Pen Drive)`**, gera um `.zip` pronto com `SuporteCRD-XP.exe`, `config.json` (token de instalação válido por 7 dias, reutilizável em várias máquinas da mesma unidade), `Instalar_Suporte_CRD_XP.bat`, `Desinstalar_Suporte_CRD_XP.bat` e `LEIA-ME.txt`.
- **Controle Remoto HTML5 Próprio & CMD XP ([`XPRemoteDesktop.vue`](web/src/components/agents/XPRemoteDesktop.vue))**:
  - Ao abrir **Assumir Controle (Take Control)** em uma máquina XP, abre automaticamente o viewer HTML5 dedicado com tela ao vivo (captura GDI + cursor real), controle de mouse/teclado com acentos PT-BR (`SendInput`), atalhos (`Iniciar`, `Alt+Tab`, `TaskMgr`, `Print`, Tela Cheia), barra de status nativa Win32 (`Suporte CRD | TI Conectada`) no monitor do XP e terminal **CMD XP** integrado.
  - **Zero conflito com a frota moderna**: não altera migrations de banco, não interfere no MeshCentral/NATS e ignora o auto-updater de agentes Windows 10/11.

### 4. Active Directory (AD), GPO, Push Remoto & Descoberta LAN
- **Auditoria AD × Tactical ([`ADDirectoryAuditModal.vue`](web/src/components/modals/agents/ADDirectoryAuditModal.vue))**: Lista computadores do Active Directory que ainda não possuem o agente instalado, com **Push Remoto em 1 clique** (WinRM + fallback WMI-DCOM) e **publicação automática de GPO** na raiz do domínio.
- **Detecção de Máquinas Fora do AD**: Filtro dedicado no painel e ingresso remoto no domínio diretamente pela interface.
- **Descoberta LAN sem AD ([`lan_discovery.go`](rmmagent/agent/lan_discovery.go))**: Descoberta de computadores na rede local em unidades Workgroup através de um servidor local com o agente.

### 5. Inventário, Patrimônio, Relatórios Executivos & CLI Central
- **Inventário & Ativos/Passivos de Rede ([`InventoryManagerModal.vue`](web/src/components/modals/agents/InventoryManagerModal.vue))**: Controle de número de patrimônio, setor e responsável tanto em computadores monitorados quanto em ativos manuais sem agente (impressoras, switches, nobreaks, roteadores, equipamentos médicos), com importação em massa via CSV.
- **Central de Relatórios ([`FleetReportsModal.vue`](web/src/components/modals/reports/FleetReportsModal.vue))**: Resumo executivo por unidade/cliente e exportação filtrada em **Excel/CSV** e **PDF**.
- **Console CLI Central da Frota ([`FleetServerCLIModal.vue`](web/src/components/modals/core/FleetServerCLIModal.vue))**: Execução centralizada de comandos em lote em múltiplos agentes com saída consolidada.

### 6. Agente Go Moderno (`rmmagent/agent/`) & 6 Abas Enterprise
- **+18 novos comandos RPC via NATS**:
  - **Telemetria & S.M.A.R.T. ([`telemetry.go`](rmmagent/agent/telemetry.go) / [`TelemetryTab.vue`](web/src/components/agents/TelemetryTab.vue))**: CPU por núcleo, RAM, discos, tráfego TX/RX, processos, uptime e saúde S.M.A.R.T.
  - **Segurança, EDR & Firewall ([`security_edr.go`](rmmagent/agent/security_edr.go) / [`SecurityEDRTab.vue`](web/src/components/agents/SecurityEDRTab.vue))**: Security Score (0–100), Defender/AV, Firewall (Windows / `ufw` / `firewalld`), BitLocker/LUKS, UAC, SMBv1, Autoruns e Administradores locais.
  - **Rede & Portas ([`network_tools.go`](rmmagent/agent/network_tools.go) / [`NetworkToolsTab.vue`](web/src/components/agents/NetworkToolsTab.vue))**: Conexões TCP/UDP com PID, Port Scanner concorrente e diagnóstico DNS/ICMP/HTTP.
  - **Self-Healing, Winget/APT/DNF & IA ([`self_healing.go`](rmmagent/agent/self_healing.go), [`winget_manager.go`](rmmagent/agent/winget_manager.go) / [`SelfHealWingetTab.vue`](web/src/components/agents/SelfHealWingetTab.vue))**: Auto-remediação de serviços/Windows Update/disco/memória/rede, gestão de pacotes (`winget`/`apt`/`dnf`) e diagnóstico assistido de causa raiz.
  - **RDP & Link HA ([`ha_mesh_rdp.go`](rmmagent/agent/ha_mesh_rdp.go) / [`RDPHAConnectivityTab.vue`](web/src/components/agents/RDPHAConnectivityTab.vue))**: Watchdog de conectividade API/NATS/Mesh e gerenciamento RDP corporativo.
  - **Suporte TI & Hardware ([`it_support_toolkit.go`](rmmagent/agent/it_support_toolkit.go) / [`ITSupportHardwareTab.vue`](web/src/components/agents/ITSupportHardwareTab.vue))**: BIOS/Service Tag, impressoras/spooler, GPO/AD, broadcast em tela e pontos de restauração.
- **Novos tipos de Checks (`checks/models.py`)**: `port_check`, `ssl_cert`, `process_check`, `security_posture`, `smart_disk` e flag `auto_remediate`.

---

## Mapa dos Principais Endpoints Adicionados (`/agents/...`)

| Categoria | Endpoints | Módulo Backend |
| :--- | :--- | :--- |
| **Frota, AD & Inventário** | `GET /agents/executive-summary/`, `POST /agents/fleet-sync/`, `POST /agents/fleet-bulk-cli/`, `GET/POST /agents/ad-directory-audit/`, `POST /agents/ad-push-install/`, `POST /agents/ad-publish-gpo/`, `GET/POST /agents/inventory-assets/`, `POST /agents/inventory-assets/import/`, `GET/POST /agents/<id>/inventory-tag/` | [`views_enhanced.py`](api/tacticalrmm/agents/views_enhanced.py) |
| **Abas Enterprise por Agente** | `/agents/<id>/telemetry/`, `/security-audit/`, `/firewall/`, `/network/`, `/self-heal/`, `/winget/`, `/ai-diagnostics/`, `/ha-link/`, `/rdp/`, `/hardware-inventory/`, `/printers/`, `/it-support/`, `/ad-server/`, `/lan-discovery/` | [`views_enhanced.py`](api/tacticalrmm/agents/views_enhanced.py) |
| **Widget Suporte CRD & Chat** | `GET/POST /agents/<id>/support-overlay/`, `GET/POST /agents/support-overlay/client/<session_id>/` | [`views_support_overlay.py`](api/tacticalrmm/agents/views_support_overlay.py) |
| **Agente Nativo Windows XP** | `GET/POST /agents/xp-installer/`, `POST /agents/xp-agent/register/`, `POST /agents/xp-agent/checkin/`, `GET /agents/xp-agent/poll/<id>/`, `POST /agents/xp-agent/frame/<id>/`, `GET /agents/xp-agent/input/<id>/`, `POST /agents/xp-agent/cmd-result/<id>/`, `POST /agents/<id>/xp-remote/`, `GET /agents/<id>/xp-remote/frame/` | [`views_xp_agent.py`](api/tacticalrmm/agents/views_xp_agent.py) |
| **Modo Bancos / Notas Mesh** | `GET/POST /agents/mesh-pause-note/`, `POST /agents/<id>/meshcentral/recover/` | [`views.py`](api/tacticalrmm/agents/views.py) |

---

## Instalação Passo a Passo (Servidor e Agentes)

### 1. Requisitos do Servidor
- **Sistema Operacional Linux:** Debian `11 / 12 / 13`, Ubuntu `20.04 / 22.04 / 24.04 / 26.04` ou Fedora / Rocky / AlmaLinux `38–42+` (64-bit).
- **Hardware recomendado:** mínimo `4 GB RAM` (recomendado `8 GB`), `2+ vCPUs` e `30+ GB` de disco.
- **DNS e Portas:** 3 subdomínios apontando para o servidor (`rmm.seudominio.com`, `api.seudominio.com`, `mesh.seudominio.com`) e portas TCP `80`, `443` e `4222` liberadas.

### 2. Instalar o Servidor (1 comando após clonar)
```bash
git clone https://github.com/WallisonWS/tactical-rmm-enhanced.git
cd tactical-rmm-enhanced
chmod +x install.sh update.sh
./install.sh
```
> **Ambiente interno / laboratório (sem domínio público ou SSL autoassinado):**
> ```bash
> ./install.sh --insecure --skip-ram-check
> ```

### 3. Instalar Agentes nos Computadores
1. **Windows 10 / 11 / Server e Linux (Ubuntu, Debian, Fedora):**
   - Acesse o painel web → menu **Agentes → `Instalar Agente`**, escolha o Cliente/Unidade e o sistema operacional, e execute o instalador gerado (`.ps1`, `.exe` ou `.sh` para Linux).
   - Em ambientes com Active Directory, use **Agentes → `Auditoria AD × Tactical`** para instalar em lote via Push Remoto ou publicar GPO.
2. **Windows XP (32-bit via Pen Drive):**
   - Acesse **Agentes → `Instalar Agente Windows XP (Pen Drive)`**, escolha Cliente/Unidade e baixe `SuporteCRD-XP-<Site>.zip`.
   - Extraia **todos os 5 arquivos** para uma pasta no pen drive e execute **`Instalar_Suporte_CRD_XP.bat`** na máquina Windows XP.

> Para o comando completo de atualização em produção (sem perda de `env-config.js` e binários) e checklist de testes, consulte [`docs/GUIA_IMPLANTACAO_E_TESTES.md`](docs/GUIA_IMPLANTACAO_E_TESTES.md).

---

## Como Utilizar no Dia a Dia (Resumo Rápido)

1. **Primeiro acesso:** entre no painel, escolha o idioma (`PT / EN / ES`) e a paleta claro/escuro no canto superior direito, e cadastre seus **Clientes** e **Unidades/Sites**.
2. **Acesso Remoto (Windows 10/11/Server):** clique em **Assumir Controle** → **`Conectar`** para abrir o widget flutuante na tela do usuário, conversar pelo **Chat ao Vivo** (minimizável + sino `🔔`/`🔕`) e desenhar na tela com **`Anotar`** (`Ctrl+Z` / `C` / `ESC`).
3. **Modo Bancos:** em PCs com módulo de segurança bancário, clique com o botão direito → **Pausar Mesh** (temporário ou permanente) e acompanhe tudo no filtro rápido **`Mesh Desativado`**.
4. **Windows XP:** gere o `.zip` em **Agentes → `Instalar Agente Windows XP (Pen Drive)`**, extraia no pen drive e execute **`Instalar_Suporte_CRD_XP.bat`** no XP — depois controle a tela e o **CMD XP** direto pelo navegador.
5. **AD, Inventário e Relatórios:** use **Auditoria AD × Tactical** para instalar agentes faltantes por Push/GPO, **Inventário & Patrimônio** para gerenciar PCs e ativos de rede (com importação CSV) e **Relatórios** para exportar Excel/PDF por unidade.
6. **Diagnóstico em Segundo Plano:** selecione qualquer máquina e use as 6 abas inferiores (*Telemetria ao Vivo*, *Segurança & EDR*, *Rede & Portas*, *Auto-Cura & IA*, *RDP & Link HA* e *Suporte TI & Hardware*).

> **Tutorial completo ilustrado em passos:** leia o **[Manual de Uso Passo a Passo (`docs/MANUAL_DE_USO.md`)](docs/MANUAL_DE_USO.md)**.

---

## Documentação Detalhada

- **[Manual de Uso Passo a Passo](docs/MANUAL_DE_USO.md)** — Tutorial completo de operação diária para técnicos e administradores (Take Control, Chat, Anotação, Modo Bancos, Windows XP, AD/GPO, Inventário/Patrimônio, Relatórios, CLI Central e 6 abas Enterprise).
- **[Guia Completo de Implantação, Atualização e Testes](docs/GUIA_IMPLANTACAO_E_TESTES.md)** — Instalação do servidor (Debian, Ubuntu, Fedora e Windows), deploy seguro em produção, instalação de agentes modernos e Windows XP, e checklist de validação.
- **[Documentação Técnica do Agente Windows XP (`xp-agent/`)](xp-agent/README.md)** — Arquitetura Win32/Go 1.10.8, TLS 1.2 embarcado, protocolo de streaming/input/CMD, recompilação e diagnóstico.
- **[Dossiê de Engenharia Reversa REA](docs/REA_REVERSE_ENGINEERING_DOSSIER.md)** — Mapeamento estrutural original e ledger de evidências ([`docs/rea_evidence_ledger.json`](docs/rea_evidence_ledger.json)).

---

## Licenciamento e Direitos de Uso

Este repositório adota licenciamento transparente separando os módulos autorais independentes da base upstream:

| Escopo | Licença | Direitos Principais |
| :--- | :--- | :--- |
| **Módulos 100% autorais independentes** (ex.: [`xp-agent/`](xp-agent/)) | **MIT License** ([`xp-agent/LICENSE.md`](xp-agent/LICENSE.md)) | **Uso, modificação, distribuição e venda comercial autorizados** quando usados/distribuídos de forma independente, preservando o aviso de copyright. |
| **Plataforma base e obras derivadas do Tactical RMM** (`api/`, `web/`, `rmmagent/`, `natsapi/`) | **Tactical RMM License v1.0** ([`LICENSE.md`](LICENSE.md)) | Uso gratuito para gestão **interna (*in-house*)** e **prestação de serviços gerenciados de TI (MSP)** a clientes. Venda direta do software base/derivado ou SaaS requer autorização prévia da **AmidaWare Inc.** |

Consulte os detalhes completos em [`LICENSE_CUSTOM_MODULES.md`](LICENSE_CUSTOM_MODULES.md) e [`LICENSE.md`](LICENSE.md).
