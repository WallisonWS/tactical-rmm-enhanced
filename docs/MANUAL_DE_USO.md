# Manual de Uso Passo a Passo — Suporte CRD (Tactical RMM Enhanced)

Este guia ensina, do zero e de forma prática, como a equipe de TI utiliza todas as ferramentas do painel no dia a dia: desde o primeiro acesso até acesso remoto com chat/anotações, Modo Bancos, controle remoto de Windows XP, Auditoria AD, Inventário de Patrimônio, Relatórios e Automação.

---

## 1. Primeiro Acesso, Idioma e Tema Visual

1. Abra o endereço do painel web (ex.: `https://rmm.seudominio.com`) e faça login com seu usuário e senha de administrador/técnico (e código 2FA, se habilitado).
2. **Trocar idioma (`PT / EN / ES`):** no canto superior direito da barra do topo, clique no seletor de bandeiras para alternar instantaneamente entre **Português (BR)**, **Inglês** e **Espanhol**.
3. **Trocar tema / paleta de cores:** ao lado do seletor de idioma, clique no ícone de paleta para escolher entre os **6 temas corporativos** (modos claro e escuro) — a preferência fica salva automaticamente no seu navegador.

---

## 2. Cadastro de Clientes/Unidades e Navegação no Painel

1. **Criar Cliente e Unidade (Site):**
   - No menu superior, acesse **Clientes** (ou clique no ícone de gerenciamento na barra lateral esquerda).
   - Cadastre a **Empresa/Cliente** e adicione as **Unidades/Sites** correspondentes (ex.: Matriz, Filial, Sala de Exames).
2. **Barra de KPIs e Filtros Rápidos:**
   - No topo da tabela de máquinas, acompanhe os contadores da frota e clique nos filtros rápidos para isolar exatamente o que precisa:
     - **Todos** — lista completa do cliente/unidade selecionada;
     - **Online / Offline** — disponibilidade em tempo real;
     - **Vencidos / Desconectados** — máquinas sem comunicação recente;
     - **Mesh Desativado** — máquinas com o acesso remoto pausado (ex.: Modo Bancos);
     - **Fora do AD** — estações Windows fora do domínio Active Directory.
   - Use a barra de busca para localizar instantaneamente por **hostname**, **usuário logado**, **IP** ou **descrição**.

---

## 3. Acesso Remoto (Take Control), Widget Flutuante, Chat e Anotação

### 3.1 Como conectar em um computador Windows 10 / 11 / Server
1. Na tabela de agentes, clique no ícone de **Assumir Controle (Take Control)** na linha do computador (ou clique com o botão direito → **Assumir Controle**).
2. Uma nova aba será aberta com a barra superior de status (`Status do Agente TRMM`, `NATS`, `Mesh`).
3. Clique no botão **`Conectar`** dentro da área de visualização:
   - Em menos de **1 segundo**, o **widget flutuante de atendimento** aparece no canto da tela do usuário com o selo **`● AO VIVO`**, nome do técnico e cronômetro da sessão.

### 3.2 Usando o Chat ao Vivo e o Sino de Notificações (`🔔`/`🔕`)
- **Na tela do técnico (`Take Control`):**
  - A gaveta **Chat ao Vivo** abre no canto inferior esquerdo (sem cobrir o widget do usuário).
  - Use os botões de **respostas rápidas** ou digite sua mensagem e pressione `Enter`.
  - Clique em **`—` (Minimizar)** para recolher o chat em uma pílula compacta no canto inferior esquerdo.
  - Clique no **sino (`🔔` / `🔕`)** (disponível na barra superior, no cabeçalho do chat e na pílula minimizada) para ativar ou silenciar alertas sonoros e prévia flutuante quando o usuário enviar mensagem.
- **Na tela do usuário (widget flutuante):**
  - O usuário pode clicar em **`Chat`** para conversar com a TI em tempo real, **`Print`** para capturar a tela (salva na pasta da Área de Trabalho e copia para a área de transferência), **`Pasta`** para abrir a pasta de suporte, **`Ocultar`** para recolher o painel para uma aba discreta na borda da tela, ou **`×`** para encerrar a sessão.

### 3.3 Como desenhar na tela do usuário (`Anotar`)
1. Clique em **`Anotar`** no widget flutuante (funciona inclusive em computadores com **2 ou mais monitores**).
2. Escolha a cor (**Verde**, **Vermelho**, **Amarelo** ou **Azul**) e o modo (**Caneta**, **Destaque** ou **Borracha**).
3. Atalhos rápidos enquanto anota:
   - **`Ctrl + Z`** — desfaz o último traço;
   - **`C`** — limpa todos os desenhos;
   - **`ESC`** (ou botão **Sair**) — fecha a camada de anotação e devolve o controle normal do mouse.
4. Ao clicar em **`Desconectar`** (ou fechar a aba *Take Control*), tanto a anotação quanto o widget flutuante desaparecem automaticamente da tela do usuário.

---

## 4. Como Usar o Modo Bancos (`Mesh Desativado`)

Alguns sistemas bancários (módulos de segurança como Warsaw/Guardião) entram em conflito quando o serviço MeshAgent está rodando em segundo plano.

1. **Pausar o Mesh em uma máquina:**
   - Clique com o botão direito no computador (ou use o botão **Modo Bancos (Mesh)** na barra superior do *Take Control*).
   - Escolha **Pausa Temporária** (reativa automaticamente após o tempo escolhido) ou **Pausa Permanente** (permanece desativado até a TI reativar).
   - O agente passa a exibir o badge persistente **`Mesh Pausado / Desativado`** e aparece no filtro rápido **`Mesh Desativado`**.
2. **Registrar nota para a equipe:**
   - Na visualização da categoria `Mesh Desativado` ou nas notas do agente, registre o motivo (ex.: *"PC do Financeiro — acesso ao Internet Banking"*).
3. **Reativar quando precisar acessar novamente:**
   - Clique com o botão direito na máquina → **Retomar Mesh** (ou clique em **Recuperar Conexão** dentro do *Take Control*) — o serviço volta a ficar online em segundos.

---

## 5. Como Controlar Máquinas com Windows XP (Pen Drive + HTML5 + CMD)

1. **Gerar o instalador no painel:**
   - Menu superior **Agentes → `Instalar Agente Windows XP (Pen Drive)`**.
   - Selecione o **Cliente**, a **Unidade/Site**, o tipo (*Estação* ou *Servidor*) e clique em **`Baixar Pacote Pen Drive (.zip)`**.
2. **Instalar na máquina Windows XP:**
   - Extraia **todos os 5 arquivos** do `.zip` para uma pasta no pen drive (ex.: `E:\SuporteCRD-XP\`).
   - No computador XP, abra a pasta e dê dois cliques em **`Instalar_Suporte_CRD_XP.bat`**.
   - Após aparecer **`INSTALACAO CONCLUIDA COM SUCESSO!`**, remova o pen drive. Em ~5–10 segundos o computador aparece **Online** no painel.
   - *(O mesmo pen drive pode ser usado em várias máquinas XP da mesma unidade durante 7 dias.)*
3. **Acessar a tela e o CMD do Windows XP:**
   - Clique em **Assumir Controle (Take Control)** na máquina XP — o painel abre automaticamente o **Controle Remoto HTML5 XP**.
   - Clique em **`Conectar`** para ver a tela ao vivo (use o seletor de qualidade se a rede for lenta).
   - Controle mouse e teclado normalmente; para textos longos com acentuação PT-BR, use o campo **`Enviar Texto`**.
   - Use os botões rápidos da barra superior: **`Iniciar`**, **`Alt+Tab`**, **`TaskMgr`**, **`Print`**, **`Tela Cheia`** e **`CMD XP`** (abre o terminal remoto oculto para rodar comandos como `ipconfig`, `ping`, `tasklist` ou `net start` sem atrapalhar a tela do usuário).

---

## 6. Auditoria Active Directory (AD), Push Remoto e GPO

1. **Descobrir máquinas do domínio sem agente:**
   - No menu superior, acesse **Agentes → `Auditoria AD × Tactical (Computadores Faltantes)`**.
   - Selecione um servidor do domínio (ou controlador AD) que já tenha o agente instalado e clique em **Executar Auditoria**.
   - O sistema compara a lista do AD com os computadores já cadastrados no RMM e exibe exatamente os **faltantes**.
2. **Instalar remotamente sem ir até a máquina:**
   - Clique em **Push Remoto** ao lado da máquina desejada (ou **Instalar em Todos**) — o sistema tenta via WinRM e faz fallback automático para WMI-DCOM.
   - Ou clique em **Publicar GPO no AD** para distribuir a instalação automaticamente via diretiva de grupo no domínio.
3. **Máquinas Fora do AD:**
   - Clique no filtro rápido **`Fora do AD`** para listar estações Workgroup e utilize a ação de ingresso no domínio diretamente pelo painel quando necessário.

---

## 7. Inventário, Patrimônio & Ativos/Passivos de Rede

1. **Etiquetar patrimônio em computadores com agente:**
   - Clique em um computador na tabela → abra a aba **Resumo (`Summary`)** → preencha **Patrimônio**, **Setor/Localização**, **Responsável** e clique em **Salvar**.
2. **Gerenciar equipamentos sem agente (impressoras, switches, nobreaks, equipamentos médicos):**
   - Acesse **Agentes → `Inventário, Patrimônio & Ativos/Passivos de Rede`**.
   - Clique em **Novo Ativo** para cadastrar switches, patch panels, roteadores, impressoras ou equipamentos dedicados com IP, MAC, número de série, patrimônio e localização.
   - **Importação em massa (CSV):** clique em **Importar CSV**, baixe o modelo de planilha, preencha seus ativos e importe dezenas ou centenas de itens de uma só vez.

---

## 8. Relatórios Executivos e Console CLI Central

### 8.1 Gerar Relatórios (Excel/CSV e PDF)
1. No menu superior, acesse **Relatórios** (ou clique no botão **`Relatórios`** na barra de ações).
2. Escolha o escopo (**Todos os Clientes**, um **Cliente** específico ou uma **Unidade/Site**) e o tipo de relatório (Resumo Executivo por Unidade, Frota Completa, Inventário/Patrimônio, Máquinas Offline, Patches).
3. Clique em **Exportar Excel/CSV** ou **Exportar PDF** para baixar o documento pronto para envio à diretoria.

### 8.2 Console CLI Central da Frota
1. Clique no botão **`CLI`** no cabeçalho superior (ou em **Ferramentas → Console CLI Central**).
2. Selecione uma unidade ou marque múltiplas máquinas simultaneamente.
3. Escolha o shell (`CMD` ou `PowerShell`), digite o comando desejado e clique em **Executar** — a saída de cada computador aparece organizada em tempo real na mesma janela.

---

## 9. As 6 Abas Enterprise por Computador

Ao clicar em qualquer computador da lista, use o painel inferior para diagnósticos sem precisar interromper o usuário:

| Aba | O que você pode fazer sem interromper o usuário |
| :--- | :--- |
| **Telemetria ao Vivo** | Ver CPU por núcleo, uso de RAM, espaço em disco, tráfego de rede (TX/RX), uptime e saúde física **S.M.A.R.T.** dos HDs/SSDs. |
| **Segurança & EDR** | Conferir o **Security Score (0–100)**, status do Antivírus/Defender, BitLocker/LUKS, UAC, SMBv1, programas na inicialização, administradores locais e **gerenciar regras do Firewall** (abrir/bloquear portas TCP/UDP). |
| **Rede & Portas** | Listar todas as conexões TCP/UDP ativas com o respectivo processo/PID, rodar **Port Scanner** interno e executar diagnóstico DNS/ICMP/HTTP (`NetDiag`). |
| **Auto-Cura & IA** | Rodar **Self-Healing** (reparar serviços parados, fila do Windows Update, limpeza profunda de temporários, otimização de RAM e reset de rede), atualizar programas em 1 clique via **Winget / APT / DNF** e gerar **Diagnóstico de Causa Raiz (IA)**. |
| **RDP & Link HA** | Testar a saúde completa do elo **Agente ↔ API ↔ NATS ↔ Mesh** com latência em milissegundos e habilitar/gerenciar **RDP corporativo**. |
| **Suporte TI & Hardware** | Consultar BIOS/Service Tag, reiniciar **Spooler de Impressão** e gerenciar impressoras, forçar `gpupdate`, enviar **mensagem em tela (Broadcast)** ao usuário e gerenciar pontos de restauração. |

---

## 10. Fluxo Recomendado no Atendimento de TI

1. **Recebeu chamado de um usuário?** Busque o nome ou hostname na barra de pesquisa.
2. **Cheque primeiro sem incomodar:** olhe **Telemetria ao Vivo** e **Suporte TI & Hardware** (ex.: disco cheio ou Spooler travado você resolve em 1 clique em segundo plano).
3. **Precisa ver a tela?** Clique em **Assumir Controle** → **`Conectar`** → avise o usuário pelo **Chat ao Vivo** e use **`Anotar`** para orientar visualmente.
4. **Computador antigo com Windows XP?** Use o pacote do pen drive uma única vez e controle sempre pelo navegador com **Controle Remoto HTML5 + CMD XP**.
5. **Fim do mês / reunião com diretoria?** Abra **Relatórios** e exporte o resumo executivo por unidade em PDF/Excel em segundos.
