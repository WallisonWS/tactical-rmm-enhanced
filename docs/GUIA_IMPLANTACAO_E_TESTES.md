# Guia Completo de Implantação, Atualização e Testes — Suporte CRD (Tactical RMM Enhanced)

Este guia reúne o passo a passo operacional para instalar, atualizar em produção sem perda de configuração e validar o servidor **Suporte CRD** e seus agentes em **Linux (Debian, Ubuntu, Fedora)**, **Windows moderno (10 / 11 / Server)** e **Windows XP (32-bit via Pen Drive)**.

---

## 1. Instalação do Servidor no Linux (Debian, Ubuntu e Fedora)

O script `install.sh` detecta automaticamente a distribuição (`/etc/os-release`) e suporta nativamente:
- **Debian:** `11 (Bullseye)`, `12 (Bookworm)`, `13 (Trixie)+` via `apt`
- **Ubuntu:** `20.04 LTS`, `22.04 LTS`, `24.04 LTS`, `26.04+` (e derivados) via `apt`
- **Fedora / Enterprise Linux:** `Fedora 38–42+`, `RHEL`, `Rocky Linux` e `AlmaLinux` via `dnf` (incluindo `firewalld`, `SELinux`, `postgresql-server` e `redis.service`)

```bash
git clone https://github.com/WallisonWS/tactical-rmm-enhanced.git
cd tactical-rmm-enhanced
chmod +x install.sh update.sh
./install.sh
```

> **Laboratório / Homologação (sem domínio público ou com certificado autoassinado):**
> ```bash
> ./install.sh --insecure --skip-ram-check
> ```
> Durante a instalação, o script compila automaticamente o frontend Vue 3 em `/var/www/rmm/dist` e os binários do agente Go (`rmmagent`) em `/var/www/rmm/dist/agents/`.

---

## 2. Atualização Segura em Produção (Deploy Zero-Perda)

Ao atualizar um servidor já em operação (ex.: em `/rmm`), **sempre preserve** `/var/www/rmm/dist/env-config.js`, os instaladores em `/var/www/rmm/dist/agents/` e o binário nativo do Windows XP (`SuporteCRD-XP.exe`).

```bash
cd /rmm && git pull && sudo systemctl restart rmm && \
cp -a /var/www/rmm/dist/env-config.js /tmp/trmm_env.js && \
rm -rf /tmp/trmm_agents && ([ -d /var/www/rmm/dist/agents ] && cp -a /var/www/rmm/dist/agents /tmp/trmm_agents || true) && \
cd /rmm/web && NODE_OPTIONS="--max-old-space-size=4096" npx quasar build && \
SRC=$([ -f /rmm/web/dist/index.html ] && echo /rmm/web/dist || echo /rmm/web/dist/spa) && \
sudo rm -rf /var/www/rmm/dist/* && sudo cp -a "$SRC/." /var/www/rmm/dist/ && \
sudo cp -a /tmp/trmm_env.js /var/www/rmm/dist/env-config.js && \
sudo mkdir -p /var/www/rmm/dist/agents && \
([ -d /tmp/trmm_agents ] && sudo cp -a /tmp/trmm_agents/. /var/www/rmm/dist/agents/ || true) && \
sudo cp -a /rmm/xp-agent/SuporteCRD-XP.exe /var/www/rmm/dist/agents/SuporteCRD-XP.exe && \
sudo chown -R www-data:www-data /var/www/rmm/dist && sudo systemctl reload nginx && \
echo "ATUALIZACAO_OK"
```

> Se houver novas migrations de banco em algum release futuro, execute antes do `systemctl restart rmm`:
> ```bash
> cd /rmm/api/tacticalrmm && /rmm/api/env/bin/python manage.py migrate --no-input
> ```

Após o `ATUALIZACAO_OK`, pressione **`Ctrl + Shift + R`** no navegador para limpar o cache do SPA.

---

## 3. Instalação de Agentes Modernos (Windows 10/11/Server e Linux)

### Pelo Painel Web (**Agentes → Instalar Agente**)
1. **Windows 10 / 11 / Server 2016–2025:**
   - **PowerShell (`.ps1`)**: script automatizado com suporte a `--insecure` e auto-recuperação do serviço `tacticalrmm` (`sc.exe failure`).
   - **Standard EXE / Generated EXE**: instalador compilado pronto para distribuição ou GPO.
   - **Push Remoto via AD / GPO**: acesse **Agentes → `Auditoria AD × Tactical (Computadores Faltantes)`** para instalar em lote via WinRM/WMI-DCOM ou publicar GPO no domínio.
2. **Linux (Ubuntu / Debian / Fedora):**
   - Não exige assinatura paga (Code Signing).
   - Selecione **Universal (Auto-Detectar)** ou a distro específica; caso o binário pré-compilado não esteja acessível, `agent_linux.sh` compila automaticamente em Go local.
3. **Instalador PowerShell Standalone (`install-windows.ps1`):**
   ```powershell
   cd <caminho-do-repositorio>
   .\install-windows.ps1
   # ou direto:
   .\install-windows.ps1 -Mode Agent -ApiUrl "https://api.seudominio.com" -ClientId 1 -SiteId 1 -AuthToken "SEU_TOKEN" -EnableRDP -EnablePing
   ```

---

## 4. Instalação em Máquinas Legadas com Windows XP (Pen Drive)

Para estações legadas com **Windows XP (32-bit)** (ex.: equipamentos médicos ou industriais sem suporte a .NET moderno/TLS 1.2 do SO):

1. No painel **Suporte CRD**, acesse **Agentes → `Instalar Agente Windows XP (Pen Drive)`**.
2. Confirme o aviso verde indicando que `SuporteCRD-XP.exe` está pronto no servidor.
3. Selecione o **Cliente**, a **Unidade/Site**, o **Tipo** (*Estação* ou *Servidor*) e, se desejar, uma **Descrição** do equipamento.
4. Clique em **`Baixar Pacote Pen Drive (.zip)`** (`SuporteCRD-XP-<Site>.zip`).
5. **Extraia todos os 5 arquivos** do `.zip` para uma pasta no pen drive (ex.: `E:\SuporteCRD-XP\`). *Não execute de dentro do `.zip`.*
6. Na máquina **Windows XP**, abra a pasta do pen drive e dê dois cliques em **`Instalar_Suporte_CRD_XP.bat`**.
7. Aguarde **`INSTALACAO CONCLUIDA COM SUCESSO!`**, pressione qualquer tecla e remova o pen drive.
8. Em ~5 a 10 segundos a máquina aparece **Online** no painel, pronta para **Assumir Controle (Take Control)** (tela ao vivo HTML5 + teclado/mouse + **CMD XP**).

### Dicas e Diagnóstico no Windows XP
- **Mesmo pen drive para vários PCs XP:** o token gerado no `.zip` vale por **7 dias** e pode ser instalado em várias máquinas XP da mesma unidade (cada máquina gera seu próprio `agent_id` e token de autenticação exclusivo em `C:\SuporteCRD-XP\config.json`).
- **Logs locais:** verifique `C:\SuporteCRD-XP\agent.log` na máquina XP em caso de bloqueio de firewall/proxy ou erro de conectividade.
- **Desinstalação limpa:** execute `C:\SuporteCRD-XP\Desinstalar_Suporte_CRD_XP.bat`.
- Detalhes técnicos e recompilação em [`xp-agent/README.md`](../xp-agent/README.md).

---

## 5. Desenvolvimento Local do Frontend

```bash
cd <caminho-do-repositorio>/web
npm install --legacy-peer-deps
npm run dev
```

---

## 6. Checklist de Validação Pós-Deploy

- [ ] **Dashboard & Idiomas:** Alternar `PT / EN / ES` no topo, testar paletas claro/escuro e conferir KPIs e badges por Cliente/Unidade.
- [ ] **6 Abas Enterprise:** Validar *Telemetria ao Vivo*, *Segurança & EDR*, *Rede & Portas*, *Auto-Cura & IA*, *RDP & Link HA* e *Suporte TI & Hardware*.
- [ ] **Take Control + Widget Suporte CRD (Windows 10/11):**
  - Abrir Take Control → clicar em **Conectar** → confirmar abertura instantânea do widget `Suporte CRD` no canto da tela remota.
  - Enviar/receber mensagens no **Chat ao Vivo**, minimizar o chat do técnico e testar o sino de notificações (`🔔`/`🔕`).
  - Testar o botão **`Anotar`** (desenhar em múltiplos monitores, `Ctrl+Z`, `C`, `ESC`).
  - Clicar em **Desconectar** → confirmar que o widget desaparece em `< 1 s` e reaparece instantaneamente ao reconectar.
- [ ] **Modo Bancos:** Pausar Mesh temporariamente/permanentemente, conferir badge e filtro **`Mesh Desativado`** e retomar o serviço.
- [ ] **Auditoria AD, Inventário & Relatórios:** Abrir *Auditoria AD × Tactical*, *Inventário & Patrimônio* e exportar relatório Excel/PDF em *Relatórios*.
- [ ] **Windows XP:** Baixar `SuporteCRD-XP-<Site>.zip`, instalar via `Instalar_Suporte_CRD_XP.bat` e testar tela ao vivo + terminal **CMD XP**.
