# Licenciamento dos Módulos Autorais e Compatibilidade com a Base Upstream

Este repositório combina **dois grupos distintos de código**, cada qual regido pela sua respectiva licença:

---

## 1. Módulos 100% Autorais (Licença MIT — Uso, Modificação e Venda Permitidos)

Copyright © 2026 **WallisonWS (Wallison Araújo)**

Os componentes **originais e independentes** escritos do zero neste repositório — em especial o diretório [`xp-agent/`](xp-agent/) (agente Win32 nativo em Go 1.10.8 para Windows XP com TLS 1.2 embarcado, captura GDI, injeção de entrada Win32, banner nativo e execução CMD) e os scripts/utilitários autônomos de autoria própria — são licenciados sob a **MIT License** (ver texto integral em [`xp-agent/LICENSE.md`](xp-agent/LICENSE.md)):

- **Permitido:** uso pessoal e corporativo, modificação, redistribuição, sublicenciamento e **comercialização/venda** desses módulos quando utilizados ou distribuídos de forma independente, mediante manutenção do aviso de copyright e da licença MIT.
- **Uso Comercial Dedicado / Licenciamento Customizado:** para licenciamento comercial exclusivo, customização *white-label* ou suporte dedicado desses módulos autorais, entre em contato com o autor pelo GitHub (`https://github.com/WallisonWS`).

---

## 2. Plataforma Base e Obras Derivadas do Tactical RMM

A plataforma base (`api/`, `web/`, `rmmagent/`, `natsapi/`) e as alterações diretamente derivadas do **Tactical RMM** permanecem integralmente regidas pela licença original **Tactical RMM License Version 1.0 (AmidaWare Inc. / LLC)**, disponível sem alterações em [`LICENSE.md`](LICENSE.md):

- **Permitido:** hospedar e utilizar o software para monitorar e gerenciar redes e dispositivos próprios (*in-house*) **ou** redes e dispositivos de clientes atendidos pela sua equipe/MSP (prestação de serviços gerenciados de TI).
- **Restrições da Licença Upstream (Seção 2 de [`LICENSE.md`](LICENSE.md)):** a venda direta do software base/derivado, oferta como SaaS/hospedagem gerenciada ou venda de serviços de instalação/configuração do Tactical RMM exige autorização prévia por escrito da **AmidaWare Inc.** (`https://license.tacticalrmm.com`).
- **Obras Derivadas (Seção 3 de [`LICENSE.md`](LICENSE.md)):** o código-fonte completo das alterações feitas sobre o Tactical RMM deve permanecer disponível sob os mesmos termos da licença original, preservando os avisos de copyright da AmidaWare.

---

## Resumo Rápido

| Componente | Licença Aplicável | Uso Interno / MSP | Uso e Venda Comercial Independente |
| :--- | :--- | :---: | :---: |
| **`xp-agent/`** e módulos 100% autorais independentes | **MIT License** ([`xp-agent/LICENSE.md`](xp-agent/LICENSE.md)) | Sim | **Sim** (mantendo aviso de copyright) |
| **Base Tactical RMM** (`api/`, `web/`, `rmmagent/`, `natsapi/`) | **Tactical RMM License v1.0** ([`LICENSE.md`](LICENSE.md)) | Sim | Apenas com autorização prévia da AmidaWare Inc. |
