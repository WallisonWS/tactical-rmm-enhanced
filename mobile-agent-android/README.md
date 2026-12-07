# Suporte CRD Mobile — Agente Android 24h (Inventário & Presença na Unidade)

Aplicativo Android nativo leve (Kotlin puro, Android 7.0+ / API 24–34) para manter controle automático 24/7 dos smartphones corporativos no painel **Suporte CRD**:

- **Inicia sozinho ao ligar o celular** (`BootReceiver`).
- **Serviço em segundo plano 24h** (`MonitorService`) enviando a cada 5 minutos para `/agents/mobile-agent/checkin/`:
  - Marca, Modelo, Versão Android, ID do aparelho
  - Nível de bateria (%) e estado de carregamento
  - Armazenamento livre / total (GB)
  - Tipo de rede (Wi-Fi / 4G / 5G), SSID do Wi-Fi e IP local
  - Localização GPS (quando permitido)
- **Detecção automática no servidor:** enquanto envia sinal no Wi-Fi da unidade aparece **`NA UNIDADE`**; se sair do Wi-Fi (ou mudar para 4G/Wi-Fi externo), muda automaticamente para **`SAIU DA UNIDADE`** e grava o horário exato no histórico de entradas/saídas.

## Como gerar o APK (`SuporteCRD-Mobile.apk`)

Este repositório inclui o workflow automático [`docs/ci-workflows/build-mobile-apk.yml`](../docs/ci-workflows/build-mobile-apk.yml) no GitHub Actions:
1. No GitHub, abra a aba **Actions → `Build Suporte CRD Mobile APK`** → clique em **Run workflow** (ou aguarde o build automático ao atualizar `mobile-agent-android/`).
2. Baixe o artefato **`SuporteCRD-Mobile-APK`** e copie o arquivo `SuporteCRD-Mobile.apk` para `/var/www/rmm/dist/agents/SuporteCRD-Mobile.apk` no servidor.
3. O botão **"Baixar APK Android (.apk)"** aparecerá automaticamente no modal **Inventário → Vincular Celular (QR)** e na página `/mobile-agent`!
