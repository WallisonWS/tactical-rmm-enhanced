# Agente Nativo Windows XP — `SuporteCRD-XP`

Agente leve e autossuficiente **Win32 32-bit (`x86`)** desenvolvido especificamente para permitir que computadores legados com **Windows XP (SP1 / SP2 / SP3)** apareçam **Online** no painel **Suporte CRD**, com **Controle Remoto HTML5 ao vivo** e **Terminal CMD remoto**, sem qualquer dependência externa e sem conflito com máquinas modernas (Windows 10/11, MeshCentral ou NATS).

---

## Por que um Agente Dedicado em Go 1.10.8?

O agente padrão do Tactical RMM (Go 1.21+) e o MeshAgent moderno exigem APIs do Windows Vista/7/10+ e não iniciam no Windows XP. Além disso, o stack Schannel do Windows XP não suporta **TLS 1.2** nem raízes modernas da Let's Encrypt (`ISRG Root X1/X2`).

O `SuporteCRD-XP.exe` resolve todos esses limites em um único executável (~3,5 MB):
- **PE32 compatível com WinXP**: compilado com **Go 1.10.8** (`GOOS=windows GOARCH=386 CGO_ENABLED=0`), gerando cabeçalho `MACHINE=0x014C`, `OS_VER=4.0`, `SUBSYS_VER=4.0` e `SUBSYS=2` (GUI silenciosa sem abrir janela de prompt).
- **Zero DLLs Vista+**: importa estaticamente apenas `kernel32.dll`, `ws2_32.dll` e `winmm.dll`.
- **TLS 1.2 próprio (`crypto/tls`)**: independe completamente do TLS do Windows XP, carregando os certificados raiz `ISRG Root X1` e `ISRG Root X2` embutidos no binário ([`certs.go`](certs.go)) com fallback resiliente caso o relógio da máquina XP esteja desajustado.

---

## Estrutura dos Arquivos Fonte

| Arquivo | Responsabilidade |
| :--- | :--- |
| [`main.go`](main.go) | Ciclo principal do agente: registro inicial via `install_token`, heartbeat de 20s (`/checkin/`), polling de sessões remotas e comandos (`/poll/`), streaming JPEG (`/frame/`), fila de entrada (`/input/`) e execução oculta de `cmd.exe` (`/cmd-result/`). |
| [`certs.go`](certs.go) | Pool TLS 1.2 com raízes Let's Encrypt (`ISRG Root X1` / `ISRG Root X2`) embutidas. |
| [`screen_windows.go`](screen_windows.go) | Captura de tela nativa via Win32 GDI (`GetDC`, `BitBlt`, `GetDIBits`), desenho do cursor real (`GetCursorInfo` + `DrawIconEx`), redimensionamento proporcional e codificação JPEG configurável. |
| [`input_windows.go`](input_windows.go) | Injeção de eventos de mouse, scroll, teclas virtuais (`VK_*`), atalhos (`Win`, `Alt+Tab`, `TaskMgr`, `Ctrl+Esc`) e texto Unicode PT-BR (acentos/ç) via Win32 `SendInput`. |
| [`sysinfo_windows.go`](sysinfo_windows.go) | Coleta nativa Win32 (sem WMI/PowerShell) de hostname, usuário logado, versão do Windows, CPU, memória RAM, discos, IPs locais, uptime e resolução de tela. |
| [`banner_windows.go`](banner_windows.go) | Faixa discreta nativa em Win32 GDI no topo direito (`Suporte CRD | TI Conectada`) exibida apenas durante sessões de controle remoto ativas. |
| [`SuporteCRD-XP.exe`](SuporteCRD-XP.exe) | Binário 32-bit pré-compilado e pronto para distribuição pelo servidor em `/var/www/rmm/dist/agents/SuporteCRD-XP.exe`. |

---

## Arquitetura Sem Conflito no Servidor

- **Banco de Dados:** não requer migrations. O agente XP registra-se na tabela padrão `Agent` com:
  - `mesh_node_id = ""` (ignorado com segurança pela rotina `sync_mesh_perms_task` do MeshCentral).
  - `version = "1.0.0"` (ignorado com segurança pelo auto-updater de agentes modernos `models.py:do_update()`).
  - `wmi_detail["xp_native"] = True` (sinalizador usado pelo backend e por `TakeControl.vue` para abrir automaticamente [`XPRemoteDesktop.vue`](../web/src/components/agents/XPRemoteDesktop.vue)).
- **Transporte em Tempo Real:** utiliza o Redis já presente no Tactical RMM para armazenar o último frame JPEG, a fila de mouse/teclado e resultados de comandos CMD com TTL curto (encerramento automático caso o técnico feche a aba).
- **CORS:** [`settings.py`](../api/tacticalrmm/tacticalrmm/settings.py) expõe `content-disposition`, `x-frame-seq`, `x-screen-width` e `x-screen-height` para o download do ZIP e controle de frames/resolução no navegador.

---

## Instalação via Pen Drive

1. No painel **Suporte CRD**, abra **Agentes → `Instalar Agente Windows XP (Pen Drive)`**.
2. Selecione o **Cliente** e a **Unidade/Site** e baixe `SuporteCRD-XP-<Site>.zip`.
3. Extraia **todos os arquivos** do ZIP para uma pasta no pen drive:
   - `SuporteCRD-XP.exe`
   - `config.json` (URL da API + `install_token` válido por 7 dias)
   - `Instalar_Suporte_CRD_XP.bat`
   - `Desinstalar_Suporte_CRD_XP.bat`
   - `LEIA-ME.txt`
4. Na máquina com Windows XP, execute **`Instalar_Suporte_CRD_XP.bat`**.
   - Instala em `C:\SuporteCRD-XP\`, configura auto-inicialização no Registro (`Run`) e inicia o agente em segundo plano.
   - Logs gravados em `C:\SuporteCRD-XP\agent.log`.

---

## Como Recompilar o Binário (`SuporteCRD-XP.exe`)

> **Atenção:** utilize obrigatoriamente **Go 1.10.8** (última versão oficial com suporte nativo ao kernel do Windows XP). Versões mais recentes do Go (1.11+) utilizam APIs do Windows 7+ e falham ao abrir no XP.

```powershell
# No Windows (PowerShell), apontando para o Go 1.10.8:
cd xp-agent
$env:GOOS = "windows"
$env:GOARCH = "386"
$env:CGO_ENABLED = "0"
& "<caminho-go1.10.8>\bin\go.exe" build -ldflags="-s -w -H=windowsgui" -o SuporteCRD-XP.exe .
```

```bash
# No Linux/macOS:
cd xp-agent
GOOS=windows GOARCH=386 CGO_ENABLED=0 /opt/go1.10.8/bin/go build -ldflags="-s -w -H=windowsgui" -o SuporteCRD-XP.exe .
```

Após recompilar, copie para `/var/www/rmm/dist/agents/SuporteCRD-XP.exe` no servidor (ou execute o comando de deploy completo em [`docs/GUIA_IMPLANTACAO_E_TESTES.md`](../docs/GUIA_IMPLANTACAO_E_TESTES.md)).

---

## Licença

O código-fonte autoral em `xp-agent/` é licenciado sob a **MIT License** ([`LICENSE.md`](LICENSE.md)), autorizando uso pessoal/corporativo, modificação, redistribuição e comercialização mediante preservação do aviso de copyright.
