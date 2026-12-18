<template>
  <!-- Minimized floating pill (keeps transfers alive while technician uses remote desktop) -->
  <div
    v-if="modelValue && minimized"
    class="tvft-minimized-pill row items-center no-wrap shadow-12 cursor-pointer"
    @click="emit('update:minimized', false)"
  >
    <svg class="tvft-svg-icon" viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M8 3h6l4 4v12a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"
        fill="none"
        stroke="currentColor"
        stroke-width="1.8"
      />
      <path d="M14 3v4h4" fill="none" stroke="currentColor" stroke-width="1.8" />
      <circle cx="9.5" cy="15.5" r="5" fill="#0284c7" />
      <path
        d="M7 15.5h5M10.5 13.7l1.8 1.8-1.8 1.8M8.5 13.7l-1.8 1.8 1.8 1.8"
        fill="none"
        stroke="#FFFFFF"
        stroke-width="1.35"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </svg>
    <span class="text-caption text-weight-bold text-white">
      Transferência de Arquivos
    </span>
    <q-badge
      v-if="activeJobsCount > 0"
      color="light-blue-5"
      text-color="white"
      class="text-weight-bold"
    >
      {{ activeJobsCount }} ativo(s)
    </q-badge>
    <q-badge v-else-if="jobs.length > 0" color="teal-6" text-color="white">
      {{ completedJobsCount }}/{{ jobs.length }}
    </q-badge>
    <q-icon name="open_in_full" size="14px" style="color: #99DDC8" />
    <q-btn
      dense
      flat
      round
      size="xs"
      icon="close"
      color="grey-4"
      @click.stop="closeWindow"
    >
      <q-tooltip>Fechar janela</q-tooltip>
    </q-btn>
  </div>

  <!-- Main TeamViewer-style dual-pane floating window -->
  <div
    v-if="modelValue && !minimized"
    class="tvft-overlay flex flex-center"
    :class="{ 'tvft-overlay--dark': $q.dark.isActive }"
    @keydown.stop="onWindowKeydown"
  >
    <div
      ref="windowRef"
      class="tvft-window column no-wrap shadow-20"
      :class="[
        $q.dark.isActive ? 'tvft-window--dark' : 'tvft-window--light',
        { 'tvft-window--maximized': isMaximized },
      ]"
      :style="windowPositionStyle"
    >
      <!-- Window Header (draggable when not maximized) -->
      <div
        class="tvft-header row items-center justify-between no-wrap q-px-sm"
        @pointerdown="startDrag"
      >
        <div class="row items-center no-wrap" style="gap: 8px; min-width: 0">
          <div class="tvft-header-icon flex flex-center">
            <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">
              <path
                d="M9 3h6l4 4v12a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"
                fill="none"
                stroke="#E2F1EC"
                stroke-width="1.8"
              />
              <path d="M15 3v4h4" fill="none" stroke="#E2F1EC" stroke-width="1.8" />
              <circle cx="8.5" cy="15.5" r="5.5" fill="#0284c7" stroke="#1E332F" stroke-width="1" />
              <path
                d="M5.7 15.5h5.6M9.6 13.5l2 2-2 2M7.4 13.5l-2 2 2 2"
                fill="none"
                stroke="#FFFFFF"
                stroke-width="1.4"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </div>
          <div class="column no-wrap" style="min-width: 0">
            <div class="row items-center no-wrap" style="gap: 8px; min-width: 0">
              <span class="text-subtitle2 text-weight-bold text-white ellipsis">
                Transferência de arquivos para {{ hostname || "Computador remoto" }}
              </span>
              <q-badge
                v-if="activeJobsCount > 0"
                color="light-blue-6"
                text-color="white"
                class="text-weight-bold"
              >
                <q-spinner-dots size="12px" class="q-mr-xs" />
                {{ activeJobsCount }} transferindo
              </q-badge>
              <q-badge
                v-else-if="legacyMode"
                color="amber-8"
                text-color="white"
                label="Modo Mesh (Legado)"
              />
              <q-badge
                v-else-if="remoteMode === 'denied'"
                color="negative"
                text-color="white"
                label="Sem permissão"
              />
            </div>
          </div>
        </div>

        <div class="row items-center no-wrap" style="gap: 2px" @pointerdown.stop>
          <q-btn
            dense
            flat
            round
            size="sm"
            icon="remove"
            color="grey-3"
            @click="emit('update:minimized', true)"
          >
            <q-tooltip>Minimizar (mantém transferências em andamento)</q-tooltip>
          </q-btn>
          <q-btn
            dense
            flat
            round
            size="sm"
            :icon="isMaximized ? 'close_fullscreen' : 'open_in_full'"
            color="grey-3"
            @click="toggleMaximize"
          >
            <q-tooltip>{{ isMaximized ? "Restaurar tamanho" : "Maximizar" }}</q-tooltip>
          </q-btn>
          <q-btn dense flat round size="sm" icon="close" color="white" @click="closeWindow">
            <q-tooltip>Fechar</q-tooltip>
          </q-btn>
        </div>
      </div>

      <!-- Accent bar -->
      <div class="tvft-accent-bar" />

      <!-- Hidden local file pickers -->
      <input
        ref="quickFilesInputRef"
        type="file"
        multiple
        class="tvft-hidden-input"
        @change="onQuickFilesPicked"
      />

      <!-- Legacy MeshCentral fallback / Loading / Denied -->
      <div v-if="defaultsLoading" class="col flex flex-center column q-pa-xl">
        <q-spinner-orbit color="light-blue-5" size="48px" />
        <div class="text-body2 q-mt-md">
          Conectando ao sistema de arquivos de {{ hostname || "computador remoto" }}...
        </div>
      </div>

      <div v-else-if="remoteMode === 'denied'" class="col flex flex-center column q-pa-xl text-center">
        <q-icon name="lock" color="negative" size="52px" />
        <div class="text-subtitle1 text-weight-bold q-mt-sm">
          Permissão insuficiente para Transferência de Arquivos
        </div>
        <div class="text-body2 text-grey-6 q-mt-xs" style="max-width: 460px">
          {{ remoteInitError || "Seu usuário não possui permissão para acessar arquivos neste computador." }}
        </div>
        <q-btn class="q-mt-md" unelevated no-caps color="primary" label="Fechar" @click="closeWindow" />
      </div>

      <div v-else-if="legacyMode" class="col column no-wrap" style="min-height: 0">
        <div class="row items-center justify-between q-px-md q-py-xs tvft-legacy-banner">
          <div class="row items-center no-wrap" style="gap: 8px">
            <q-icon name="info" color="amber-7" size="18px" />
            <span class="text-caption">
              {{
                remoteInitError ||
                "Este computador usa o modo legado do MeshCentral para transferência de arquivos."
              }}
            </span>
          </div>
          <q-btn
            dense
            flat
            no-caps
            size="sm"
            color="primary"
            icon="refresh"
            label="Tentar Modo Duplo Painel"
            @click="initRemoteBrowser(true)"
          />
        </div>
        <iframe
          v-if="meshFileUrl"
          :src="meshFileUrl"
          class="col"
          style="width: 100%; border: 0; min-height: 420px; background: #111827"
          allow="clipboard-read; clipboard-write"
        />
        <div v-else class="col flex flex-center column q-pa-lg text-center">
          <q-icon name="folder_off" color="warning" size="48px" />
          <div class="text-body2 q-mt-sm">
            Sessão de arquivos MeshCentral indisponível. Atualize o agente Tactical para v2.12+ ou reconecte o Mesh.
          </div>
        </div>
        <div class="tvft-footer row items-center justify-end q-px-md q-py-xs">
          <q-btn dense unelevated no-caps class="q-px-md" color="grey-7" label="Fechar" @click="closeWindow" />
        </div>
      </div>

      <!-- Native Dual-Pane TeamViewer Mode -->
      <template v-else>
        <!-- Dual Panes + Center Action Bar -->
        <div class="col tvft-body row no-wrap" style="min-height: 0">
          <!-- LEFT PANE: LOCAL COMPUTER -->
          <section
            class="col tvft-pane column no-wrap"
            :class="{ 'tvft-pane--drop': localDragOver }"
            style="min-width: 0; min-height: 0"
            @dragover.prevent="localDragOver = true"
            @dragleave="onLocalDragLeave"
            @drop.prevent="onLocalDrop"
          >
            <!-- Pane Identity Header -->
            <div class="tvft-pane-title row items-center no-wrap q-px-sm q-py-xs">
              <div class="tvft-host-avatar tvft-host-avatar--local flex flex-center">
                <q-icon name="person" size="22px" color="white" />
              </div>
              <div class="column no-wrap col" style="min-width: 0">
                <span class="text-subtitle2 text-weight-bold ellipsis">Computador local</span>
                <span class="text-caption tvft-muted ellipsis">
                  {{
                    localRootHandle
                      ? `Pasta aberta: ${localRootHandle.name}`
                      : localStagedFiles.length > 0
                        ? `${localStagedFiles.length} arquivo(s) selecionado(s) para envio`
                        : "Escolha uma pasta local para navegar ou enviar/receber"
                  }}
                </span>
              </div>
              <q-btn
                v-if="supportsDirectoryPicker"
                dense
                unelevated
                no-caps
                size="sm"
                icon="folder_open"
                label="Abrir Pasta"
                class="tvft-btn-local-pick"
                @click="pickLocalDirectory"
              >
                <q-tooltip>Selecionar pasta do seu computador (navegar, enviar e receber direto nela)</q-tooltip>
              </q-btn>
              <q-btn
                dense
                outline
                no-caps
                size="sm"
                icon="attach_file"
                label="Arquivos"
                class="q-ml-xs"
                @click="openQuickFilesPicker"
              >
                <q-tooltip>Selecionar arquivos avulsos do seu computador</q-tooltip>
              </q-btn>
            </div>

            <!-- Local Nav Bar -->
            <div class="tvft-nav row items-center no-wrap q-px-xs q-py-xs" style="gap: 3px">
              <q-btn
                dense
                flat
                round
                size="xs"
                icon="home"
                :disable="!localRootHandle"
                @click="goLocalHome"
              >
                <q-tooltip>Início da pasta local</q-tooltip>
              </q-btn>
              <q-btn
                dense
                flat
                round
                size="xs"
                icon="arrow_back"
                :disable="localHistoryIndex <= 0"
                @click="goLocalBack"
              >
                <q-tooltip>Voltar</q-tooltip>
              </q-btn>
              <q-btn
                dense
                flat
                round
                size="xs"
                icon="arrow_upward"
                :disable="localPathStack.length <= 1"
                @click="goLocalUp"
              >
                <q-tooltip>Pasta acima</q-tooltip>
              </q-btn>
              <div
                class="col tvft-path-box row items-center no-wrap q-px-xs cursor-pointer"
                @click="supportsDirectoryPicker ? pickLocalDirectory() : openQuickFilesPicker()"
              >
                <q-icon name="folder" size="14px" color="amber-7" class="q-mr-xs" />
                <span class="ellipsis text-caption">
                  {{
                    localDisplayPath ||
                    (supportsDirectoryPicker
                      ? "Clique para selecionar uma pasta local..."
                      : "Clique em Arquivos para selecionar...")
                  }}
                </span>
              </div>
              <q-btn
                dense
                flat
                round
                size="xs"
                icon="refresh"
                :disable="!localRootHandle"
                @click="refreshLocal"
              >
                <q-tooltip>Atualizar pasta local</q-tooltip>
              </q-btn>
            </div>

            <!-- Local Action Bar -->
            <div class="tvft-subbar row items-center justify-between no-wrap q-px-xs q-py-xs" style="gap: 4px">
              <div class="row items-center no-wrap" style="gap: 2px">
                <q-btn
                  dense
                  flat
                  size="xs"
                  icon="create_new_folder"
                  :disable="!localDirHandle"
                  @click="openNewFolderDialog('local')"
                >
                  <q-tooltip>Nova pasta local</q-tooltip>
                </q-btn>
                <q-btn
                  dense
                  flat
                  size="xs"
                  icon="delete_outline"
                  color="negative"
                  :disable="localSelectedIds.size === 0"
                  @click="confirmDelete('local')"
                >
                  <q-tooltip>
                    {{
                      localRootHandle
                        ? "Excluir item(ns) selecionado(s) da pasta local"
                        : "Remover arquivo(s) da lista"
                    }}
                  </q-tooltip>
                </q-btn>
              </div>
              <q-input
                v-model="localSearch"
                dense
                outlined
                clearable
                placeholder="Filtrar..."
                class="tvft-search-input"
              >
                <template v-slot:prepend>
                  <q-icon name="search" size="13px" />
                </template>
              </q-input>
            </div>

            <!-- Local Table -->
            <div class="col tvft-table-wrap" style="min-height: 0; position: relative">
              <div v-if="localDragOver" class="tvft-drop-hint flex flex-center column">
                <q-icon name="upload_file" size="38px" color="light-blue-5" />
                <span class="text-caption text-weight-bold q-mt-xs">
                  Solte para adicionar arquivos à lista local
                </span>
              </div>

              <div
                v-if="!localRootHandle && localStagedFiles.length === 0"
                class="column flex-center fit q-pa-md text-center"
              >
                <q-icon name="computer" size="42px" class="tvft-muted q-mb-xs" />
                <div class="text-body2 text-weight-medium">Selecione os arquivos ou pasta local</div>
                <div class="text-caption tvft-muted q-mt-xs q-mb-sm" style="max-width: 280px">
                  {{
                    supportsDirectoryPicker
                      ? "Abra uma pasta para navegar igual ao TeamViewer e receber arquivos direto nela, ou arraste arquivos aqui."
                      : "Seu navegador não suporta navegação direta de pastas. Use o botão Arquivos ou arraste arquivos aqui."
                  }}
                </div>
                <div class="row q-gutter-xs justify-center">
                  <q-btn
                    v-if="supportsDirectoryPicker"
                    dense
                    unelevated
                    no-caps
                    size="sm"
                    icon="folder_open"
                    label="Abrir Pasta Local"
                    class="tvft-btn-local-pick"
                    @click="pickLocalDirectory"
                  />
                  <q-btn
                    dense
                    outline
                    no-caps
                    size="sm"
                    icon="attach_file"
                    label="Selecionar Arquivos"
                    @click="openQuickFilesPicker"
                  />
                </div>
              </div>

              <table v-else class="tvft-table">
                <thead>
                  <tr>
                    <th class="tvft-col-check">
                      <input
                        type="checkbox"
                        :checked="allLocalSelected"
                        :indeterminate.prop="someLocalSelected"
                        @change="toggleSelectAllLocal"
                      />
                    </th>
                    <th class="tvft-col-name cursor-pointer" @click="toggleSort('local', 'name')">
                      Nome <span v-if="localSort.field === 'name'">{{ localSort.asc ? "▲" : "▼" }}</span>
                    </th>
                    <th class="tvft-col-size cursor-pointer" @click="toggleSort('local', 'size')">
                      Tamanho <span v-if="localSort.field === 'size'">{{ localSort.asc ? "▲" : "▼" }}</span>
                    </th>
                    <th class="tvft-col-type cursor-pointer" @click="toggleSort('local', 'type')">
                      Tipo <span v-if="localSort.field === 'type'">{{ localSort.asc ? "▲" : "▼" }}</span>
                    </th>
                    <th class="tvft-col-mod cursor-pointer" @click="toggleSort('local', 'modified')">
                      Modificado <span v-if="localSort.field === 'modified'">{{ localSort.asc ? "▲" : "▼" }}</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-if="localLoading">
                    <td colspan="5" class="text-center q-pa-md">
                      <q-spinner size="22px" color="light-blue-5" />
                    </td>
                  </tr>
                  <tr v-else-if="filteredLocalRows.length === 0">
                    <td colspan="5" class="text-center q-pa-md tvft-muted text-caption">
                      {{ localSearch ? "Nenhum item corresponde ao filtro." : "Pasta vazia." }}
                    </td>
                  </tr>
                  <tr
                    v-for="(row, idx) in filteredLocalRows"
                    :key="row.id"
                    :class="{ 'tvft-row--selected': localSelectedIds.has(row.id) }"
                    @click="onLocalRowClick(row, idx, $event)"
                    @dblclick="onLocalRowDblClick(row)"
                  >
                    <td class="tvft-col-check" @click.stop="toggleLocalRow(row.id)">
                      <input type="checkbox" :checked="localSelectedIds.has(row.id)" @change.prevent />
                    </td>
                    <td class="tvft-col-name">
                      <div class="row items-center no-wrap" style="gap: 6px; min-width: 0">
                        <q-icon
                          :name="row.type === 'folder' ? 'folder' : fileIcon(row.extension)"
                          :color="row.type === 'folder' ? 'amber-7' : 'light-blue-4'"
                          size="16px"
                        />
                        <span class="ellipsis" :title="row.name">{{ row.name }}</span>
                      </div>
                    </td>
                    <td class="tvft-col-size">
                      {{ row.type === "folder" ? "" : formatSize(row.sizeBytes) }}
                    </td>
                    <td class="tvft-col-type ellipsis">{{ row.typeLabel }}</td>
                    <td class="tvft-col-mod ellipsis">{{ row.modifiedLabel }}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <!-- Local Status Strip -->
            <div class="tvft-pane-footer row items-center justify-between q-px-sm text-caption tvft-muted">
              <span>{{ localSelectedIds.size }} objeto(s) selecionado(s)</span>
              <span>{{ filteredLocalRows.length }} item(ns)</span>
            </div>
          </section>

          <!-- CENTER TRANSFER BUTTONS (TeamViewer signature Enviar / Receber) -->
          <div class="tvft-center-bar column items-center justify-center no-wrap q-px-xs" style="gap: 10px">
            <q-btn
              unelevated
              no-caps
              class="tvft-transfer-btn tvft-transfer-btn--send"
              :disable="!canSendToRemote"
              @click="handleSendToRemote"
            >
              <div class="column items-center no-wrap">
                <q-icon name="east" size="18px" />
                <span class="text-caption text-weight-bold">Enviar</span>
              </div>
              <q-tooltip>
                Enviar {{ localSelectedIds.size }} item(ns) selecionado(s) para
                {{ remoteCurrentPath || "o computador remoto" }}
              </q-tooltip>
            </q-btn>

            <q-btn
              unelevated
              no-caps
              class="tvft-transfer-btn tvft-transfer-btn--receive"
              :disable="!canReceiveFromRemote"
              @click="handleReceiveFromRemote"
            >
              <div class="column items-center no-wrap">
                <q-icon name="west" size="18px" />
                <span class="text-caption text-weight-bold">Receber</span>
              </div>
              <q-tooltip>
                {{
                  localDirHandle
                    ? `Baixar ${remoteSelectedIds.size} item(ns) para a pasta local aberta (${localDisplayPath})`
                    : `Baixar ${remoteSelectedIds.size} item(ns) do computador remoto`
                }}
              </q-tooltip>
            </q-btn>
          </div>

          <!-- RIGHT PANE: REMOTE COMPUTER -->
          <section
            class="col tvft-pane column no-wrap"
            :class="{ 'tvft-pane--drop': remoteDragOver }"
            style="min-width: 0; min-height: 0"
            @dragover.prevent="onRemoteDragOver"
            @dragleave="onRemoteDragLeave"
            @drop.prevent="onRemoteDrop"
          >
            <!-- Pane Identity Header -->
            <div class="tvft-pane-title row items-center no-wrap q-px-sm q-py-xs">
              <div class="tvft-host-avatar tvft-host-avatar--remote flex flex-center">
                <q-icon name="desktop_windows" size="21px" color="white" />
              </div>
              <div class="column no-wrap col" style="min-width: 0">
                <span class="text-subtitle2 text-weight-bold ellipsis">
                  {{ hostname || "Computador remoto" }}
                </span>
                <span class="text-caption tvft-muted ellipsis">
                  Computador remoto &bull; {{ platformLabel }}
                </span>
              </div>
              <q-btn-dropdown
                dense
                outline
                no-caps
                size="sm"
                icon="bolt"
                label="Atalhos"
              >
                <q-list dense style="min-width: 220px">
                  <q-item
                    v-for="sc in remoteShortcuts"
                    :key="sc.label"
                    clickable
                    v-close-popup
                    @click="navigateRemote(sc.path)"
                  >
                    <q-item-section avatar style="min-width: 28px">
                      <q-icon :name="sc.icon" size="16px" color="amber-7" />
                    </q-item-section>
                    <q-item-section>
                      <q-item-label class="text-caption text-weight-medium">{{ sc.label }}</q-item-label>
                      <q-item-label v-if="sc.path" caption style="font-size: 10.5px">{{ sc.path }}</q-item-label>
                    </q-item-section>
                  </q-item>
                </q-list>
              </q-btn-dropdown>
            </div>

            <!-- Remote Nav Bar -->
            <div class="tvft-nav row items-center no-wrap q-px-xs q-py-xs" style="gap: 3px">
              <q-btn dense flat round size="xs" icon="home" @click="navigateRemote('')">
                <q-tooltip>Pasta padrão / raiz do computador remoto</q-tooltip>
              </q-btn>
              <q-btn
                dense
                flat
                round
                size="xs"
                icon="arrow_back"
                :disable="remoteHistoryIndex <= 0"
                @click="goRemoteBack"
              >
                <q-tooltip>Voltar</q-tooltip>
              </q-btn>
              <q-btn
                dense
                flat
                round
                size="xs"
                icon="arrow_forward"
                :disable="remoteHistoryIndex >= remoteHistory.length - 1"
                @click="goRemoteForward"
              >
                <q-tooltip>Avançar</q-tooltip>
              </q-btn>
              <q-btn
                dense
                flat
                round
                size="xs"
                icon="arrow_upward"
                :disable="!canGoRemoteUp"
                @click="goRemoteUp"
              >
                <q-tooltip>Pasta acima</q-tooltip>
              </q-btn>
              <q-input
                v-model="remotePathInput"
                dense
                outlined
                class="col tvft-path-input"
                placeholder="Digite o caminho remoto e pressione Enter..."
                @keyup.enter="navigateRemote(remotePathInput)"
              >
                <template v-slot:prepend>
                  <q-icon name="folder_open" size="14px" color="light-blue-5" />
                </template>
              </q-input>
              <q-btn
                dense
                flat
                round
                size="xs"
                icon="refresh"
                :loading="remoteLoading"
                @click="loadRemoteDir(remoteCurrentPath, { preserveHistory: true })"
              >
                <q-tooltip>Atualizar pasta remota</q-tooltip>
              </q-btn>
            </div>

            <!-- Remote Action Bar -->
            <div class="tvft-subbar row items-center justify-between no-wrap q-px-xs q-py-xs" style="gap: 4px">
              <div class="row items-center no-wrap" style="gap: 2px">
                <q-btn
                  dense
                  flat
                  size="xs"
                  icon="create_new_folder"
                  :disable="!remoteCurrentPath || remoteBusy"
                  @click="openNewFolderDialog('remote')"
                >
                  <q-tooltip>Nova pasta no computador remoto</q-tooltip>
                </q-btn>
                <q-btn
                  dense
                  flat
                  size="xs"
                  icon="drive_file_rename_outline"
                  :disable="remoteSelectedIds.size !== 1 || remoteBusy"
                  @click="openRemoteRenameDialog"
                >
                  <q-tooltip>Renomear item selecionado</q-tooltip>
                </q-btn>
                <q-btn
                  dense
                  flat
                  size="xs"
                  icon="delete_outline"
                  color="negative"
                  :disable="remoteSelectedIds.size === 0 || remoteBusy"
                  @click="confirmDelete('remote')"
                >
                  <q-tooltip>Excluir item(ns) no computador remoto</q-tooltip>
                </q-btn>
                <q-badge
                  color="teal-9"
                  text-color="teal-1"
                  class="q-ml-xs"
                  style="font-size: 10px; font-weight: 600"
                >
                  Todos os tipos (*.*)
                  <q-tooltip>Exibe e permite transferir qualquer tipo de arquivo, incluindo ocultos e de sistema</q-tooltip>
                </q-badge>
              </div>
              <q-input
                v-model="remoteSearch"
                dense
                outlined
                clearable
                placeholder="Filtrar..."
                class="tvft-search-input"
              >
                <template v-slot:prepend>
                  <q-icon name="search" size="13px" />
                </template>
              </q-input>
            </div>

            <!-- Remote Table -->
            <div class="col tvft-table-wrap" style="min-height: 0; position: relative">
              <div v-if="remoteDragOver" class="tvft-drop-hint flex flex-center column">
                <q-icon name="cloud_upload" size="38px" color="positive" />
                <span class="text-caption text-weight-bold q-mt-xs">
                  Solte para enviar direto para {{ remoteCurrentPath || "o computador remoto" }}
                </span>
              </div>

              <table class="tvft-table">
                <thead>
                  <tr>
                    <th class="tvft-col-check">
                      <input
                        type="checkbox"
                        :checked="allRemoteSelected"
                        :indeterminate.prop="someRemoteSelected"
                        @change="toggleSelectAllRemote"
                      />
                    </th>
                    <th class="tvft-col-name cursor-pointer" @click="toggleSort('remote', 'name')">
                      Nome <span v-if="remoteSort.field === 'name'">{{ remoteSort.asc ? "▲" : "▼" }}</span>
                    </th>
                    <th class="tvft-col-size cursor-pointer" @click="toggleSort('remote', 'size')">
                      Tamanho <span v-if="remoteSort.field === 'size'">{{ remoteSort.asc ? "▲" : "▼" }}</span>
                    </th>
                    <th class="tvft-col-type cursor-pointer" @click="toggleSort('remote', 'type')">
                      Tipo <span v-if="remoteSort.field === 'type'">{{ remoteSort.asc ? "▲" : "▼" }}</span>
                    </th>
                    <th class="tvft-col-mod cursor-pointer" @click="toggleSort('remote', 'modified')">
                      Modificado <span v-if="remoteSort.field === 'modified'">{{ remoteSort.asc ? "▲" : "▼" }}</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-if="remoteLoading && remoteRows.length === 0">
                    <td colspan="5" class="text-center q-pa-lg">
                      <q-spinner size="24px" color="light-blue-5" />
                      <div class="text-caption tvft-muted q-mt-xs">Carregando pasta remota...</div>
                    </td>
                  </tr>
                  <tr v-else-if="remoteError">
                    <td colspan="5" class="text-center q-pa-md">
                      <q-icon name="error_outline" color="negative" size="24px" />
                      <div class="text-caption text-negative q-mt-xs">{{ remoteError }}</div>
                      <q-btn
                        dense
                        flat
                        no-caps
                        size="xs"
                        color="primary"
                        label="Tentar novamente"
                        class="q-mt-xs"
                        @click="loadRemoteDir(remoteCurrentPath, { preserveHistory: true })"
                      />
                    </td>
                  </tr>
                  <tr v-else-if="filteredRemoteRows.length === 0">
                    <td colspan="5" class="text-center q-pa-md tvft-muted text-caption">
                      {{ remoteSearch ? "Nenhum item corresponde ao filtro." : "Pasta vazia." }}
                    </td>
                  </tr>
                  <tr
                    v-for="(row, idx) in filteredRemoteRows"
                    :key="row.id"
                    :class="{ 'tvft-row--selected': remoteSelectedIds.has(row.id) }"
                    @click="onRemoteRowClick(row, idx, $event)"
                    @dblclick="onRemoteRowDblClick(row)"
                  >
                    <td class="tvft-col-check" @click.stop="toggleRemoteRow(row.id)">
                      <input type="checkbox" :checked="remoteSelectedIds.has(row.id)" @change.prevent />
                    </td>
                    <td class="tvft-col-name">
                      <div class="row items-center no-wrap" style="gap: 6px; min-width: 0">
                        <q-icon
                          :name="row.type === 'folder' ? (resolveKnownWindowsJunction(row.path) ? 'drive_file_move' : 'folder') : fileIcon(row.extension)"
                          :color="row.type === 'folder' ? (row.hidden ? 'amber-4' : 'amber-7') : 'teal-4'"
                          size="16px"
                        />
                        <span
                          class="ellipsis"
                          :class="{ 'tvft-muted': row.hidden }"
                          :title="resolveKnownWindowsJunction(row.path) ? `${row.name} → ${resolveKnownWindowsJunction(row.path)}` : row.name"
                        >
                          {{ row.name }}
                        </span>
                        <q-badge
                          v-if="row.type === 'folder' && resolveKnownWindowsJunction(row.path)"
                          color="blue-grey-7"
                          text-color="grey-2"
                          style="font-size: 9px; padding: 1px 4px; flex-shrink: 0"
                        >
                          Atalho
                          <q-tooltip>Link/junção do Windows → {{ resolveKnownWindowsJunction(row.path) }}</q-tooltip>
                        </q-badge>
                        <q-badge
                          v-else-if="row.hidden || row.system"
                          color="grey-8"
                          text-color="grey-3"
                          style="font-size: 9px; padding: 1px 4px; flex-shrink: 0"
                        >
                          {{ row.system ? "Sis" : "Oculto" }}
                          <q-tooltip>{{ row.system ? "Item de sistema" : "Item oculto" }} (acesso liberado)</q-tooltip>
                        </q-badge>
                      </div>
                    </td>
                    <td class="tvft-col-size">
                      {{ row.type === "folder" ? "" : row.size || "—" }}
                    </td>
                    <td class="tvft-col-type ellipsis">
                      {{ row.type === "folder" ? "Pasta de arquivos" : (row.extension || "Arquivo").toUpperCase() }}
                    </td>
                    <td class="tvft-col-mod ellipsis">{{ row.modified || "" }}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <!-- Remote Status Strip -->
            <div class="tvft-pane-footer row items-center justify-between q-px-sm text-caption tvft-muted">
              <span>{{ remoteSelectedIds.size }} objeto(s) selecionado(s)</span>
              <div class="row items-center no-wrap" style="gap: 6px">
                <q-btn
                  v-if="remoteHasMore"
                  dense
                  flat
                  no-caps
                  size="xs"
                  color="primary"
                  :loading="remoteLoadingMore"
                  label="Carregar mais..."
                  @click="loadMoreRemote"
                />
                <span>{{ filteredRemoteRows.length }} / {{ remoteTotal || filteredRemoteRows.length }} item(ns)</span>
              </div>
            </div>
          </section>
        </div>

        <!-- BOTTOM PANEL: Fila de trabalho & Registro de eventos (TeamViewer signature!) -->
        <div class="tvft-bottom column no-wrap">
          <div class="tvft-bottom-tabs row items-center justify-between no-wrap q-px-xs">
            <div class="row items-center no-wrap">
              <button
                type="button"
                class="tvft-tab-btn"
                :class="{ 'tvft-tab-btn--active': bottomTab === 'queue' }"
                @click="bottomTab = 'queue'"
              >
                Fila de trabalho
                <span v-if="jobs.length > 0" class="tvft-tab-badge">{{ jobs.length }}</span>
              </button>
              <button
                type="button"
                class="tvft-tab-btn"
                :class="{ 'tvft-tab-btn--active': bottomTab === 'log' }"
                @click="bottomTab = 'log'"
              >
                Registro de eventos
                <span v-if="eventLog.length > 0" class="tvft-tab-badge">{{ eventLog.length }}</span>
              </button>
            </div>
            <div class="row items-center no-wrap q-pr-xs" style="gap: 6px">
              <q-btn
                v-if="bottomTab === 'log' && eventLog.length > 0"
                dense
                flat
                no-caps
                size="xs"
                label="Limpar registro"
                @click="eventLog = []"
              />
            </div>
          </div>

          <!-- Queue List -->
          <div v-if="bottomTab === 'queue'" class="tvft-bottom-content">
            <div v-if="jobs.length === 0" class="flex flex-center fit text-caption tvft-muted">
              Não há trabalhos na fila
            </div>
            <table v-else class="tvft-queue-table">
              <tbody>
                <tr v-for="job in jobs" :key="job.id">
                  <td style="width: 28px; text-align: center">
                    <q-icon
                      :name="job.direction === 'upload' ? 'east' : 'west'"
                      :color="job.direction === 'upload' ? 'positive' : 'light-blue-5'"
                      size="15px"
                    />
                  </td>
                  <td style="max-width: 260px">
                    <div class="ellipsis text-caption text-weight-medium" :title="job.name">
                      {{ job.name }}
                    </div>
                    <div class="ellipsis tvft-muted" style="font-size: 10.5px" :title="job.destinationLabel">
                      {{ job.destinationLabel }}
                    </div>
                  </td>
                  <td style="width: 170px">
                    <q-linear-progress
                      :value="job.totalBytes > 0 ? Math.min(1, job.transferredBytes / job.totalBytes) : job.status === 'completed' ? 1 : 0"
                      :indeterminate="job.status === 'initializing' || job.status === 'completing'"
                      :color="jobProgressColor(job.status)"
                      size="8px"
                      rounded
                    />
                  </td>
                  <td style="width: 140px; font-size: 11px; white-space: nowrap">
                    <span v-if="job.totalBytes > 0">
                      {{ formatSize(job.transferredBytes) }} / {{ formatSize(job.totalBytes) }}
                    </span>
                    <span v-else>{{ job.transferredBytes > 0 ? formatSize(job.transferredBytes) : "—" }}</span>
                    <span v-if="job.speedLabel && isJobActive(job.status)" class="tvft-muted q-ml-xs">
                      ({{ job.speedLabel }})
                    </span>
                  </td>
                  <td style="width: 145px; font-size: 11px">
                    <q-badge :color="jobBadgeColor(job.status)" :label="jobStatusLabel(job)" />
                    <q-tooltip v-if="job.error">{{ job.error }}</q-tooltip>
                  </td>
                  <td style="width: 40px; text-align: right">
                    <q-btn
                      v-if="isJobActive(job.status) || job.status === 'queued'"
                      dense
                      flat
                      round
                      size="xs"
                      icon="close"
                      color="negative"
                      @click="cancelJob(job)"
                    >
                      <q-tooltip>Cancelar</q-tooltip>
                    </q-btn>
                    <q-btn
                      v-else
                      dense
                      flat
                      round
                      size="xs"
                      icon="delete_outline"
                      color="grey-6"
                      @click="removeJob(job.id)"
                    >
                      <q-tooltip>Remover da fila</q-tooltip>
                    </q-btn>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- Event Log -->
          <div v-else ref="logScrollRef" class="tvft-bottom-content tvft-log-list q-px-sm q-py-xs">
            <div v-if="eventLog.length === 0" class="flex flex-center fit text-caption tvft-muted">
              Nenhum evento registrado ainda
            </div>
            <div
              v-for="ev in eventLog"
              :key="ev.id"
              class="tvft-log-line row items-start no-wrap"
              style="gap: 6px"
            >
              <span class="tvft-log-time">[{{ ev.time }}]</span>
              <q-icon :name="logIcon(ev.level)" :color="logColor(ev.level)" size="13px" style="margin-top: 2px" />
              <span class="col" style="word-break: break-word">{{ ev.message }}</span>
            </div>
          </div>
        </div>

        <!-- TeamViewer-style Footer -->
        <div class="tvft-footer row items-center justify-between no-wrap q-px-sm">
          <span class="text-caption tvft-muted">
            {{ formatSize(totalBytesDone) }} / {{ formatSize(totalBytesPlanned) }}
          </span>
          <div class="row items-center no-wrap" style="gap: 12px">
            <span class="text-caption tvft-muted">
              {{ completedJobsCount }} de {{ jobs.length }} trabalho(s) concluído(s)
            </span>
            <button
              type="button"
              class="tvft-link-btn"
              :disabled="finishedJobsCount === 0"
              @click="clearFinishedJobs"
            >
              Limpe trabalhos finalizados
            </button>
            <q-btn
              dense
              unelevated
              no-caps
              class="q-px-md"
              style="background: #283F3B; color: #FFFFFF; border: 1px solid #4A7E6E; height: 26px"
              label="Fechar"
              @click="closeWindow"
            />
          </div>
        </div>
      </template>
    </div>

    <!-- Inline New Folder Dialog -->
    <q-dialog v-model="newFolderModalOpen">
      <q-card style="min-width: 340px">
        <q-card-section class="q-pb-sm">
          <div class="text-subtitle2 text-weight-bold">
            {{ newFolderTarget === "local" ? "Nova pasta local" : "Nova pasta no computador remoto" }}
          </div>
          <div class="text-caption text-grey-6 ellipsis">
            Em: {{ newFolderTarget === "local" ? localDisplayPath : remoteCurrentPath }}
          </div>
        </q-card-section>
        <q-card-section class="q-pt-none">
          <q-input
            v-model="newFolderName"
            dense
            outlined
            autofocus
            label="Nome da pasta"
            @keyup.enter="submitNewFolder"
          />
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat no-caps label="Cancelar" v-close-popup />
          <q-btn
            unelevated
            no-caps
            color="primary"
            label="Criar Pasta"
            :disable="!newFolderName.trim()"
            :loading="remoteBusy"
            @click="submitNewFolder"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- Inline Rename Dialog (Remote) -->
    <q-dialog v-model="renameModalOpen">
      <q-card style="min-width: 340px">
        <q-card-section class="q-pb-sm">
          <div class="text-subtitle2 text-weight-bold">Renomear item remoto</div>
        </q-card-section>
        <q-card-section class="q-pt-none">
          <q-input
            v-model="renameNewName"
            dense
            outlined
            autofocus
            label="Novo nome"
            @keyup.enter="submitRemoteRename"
          />
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat no-caps label="Cancelar" v-close-popup />
          <q-btn
            unelevated
            no-caps
            color="primary"
            label="Renomear"
            :disable="!renameNewName.trim()"
            :loading="remoteBusy"
            @click="submitRemoteRename"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- Delete Confirmation Dialog -->
    <q-dialog v-model="deleteConfirmOpen">
      <q-card style="min-width: 360px">
        <q-card-section class="q-pb-sm">
          <div class="text-subtitle2 text-weight-bold">
            {{
              deleteTarget === "local"
                ? localRootHandle
                  ? "Excluir arquivo(s) local(is)?"
                  : "Remover arquivo(s) da lista?"
                : "Excluir arquivo(s) no computador remoto?"
            }}
          </div>
          <div class="text-caption text-grey-6 q-mt-xs">
            {{ deleteCount }} item(ns) será(ão) afetado(s).
            <span v-if="deleteTarget === 'remote' || localRootHandle">
              Esta ação não pode ser desfeita.
            </span>
          </div>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat no-caps label="Cancelar" v-close-popup />
          <q-btn
            unelevated
            no-caps
            color="negative"
            :label="deleteTarget === 'local' && !localRootHandle ? 'Remover' : 'Excluir'"
            :loading="remoteBusy"
            @click="executeDelete"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- Conflict Resolution Dialog (Upload / Local Receive) -->
    <q-dialog v-model="conflictDialogOpen" persistent>
      <q-card style="min-width: 400px; max-width: 520px">
        <q-card-section class="q-pb-sm">
          <div class="text-subtitle2 text-weight-bold">Arquivo já existe no destino</div>
          <div class="text-body2 q-mt-xs">
            {{ conflictMessage }}
          </div>
          <div class="q-mt-xs text-caption text-grey-6" style="max-height: 110px; overflow: auto">
            <div v-for="n in conflictNames.slice(0, 8)" :key="n">&bull; {{ n }}</div>
            <div v-if="conflictNames.length > 8">... e mais {{ conflictNames.length - 8 }} arquivo(s)</div>
          </div>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat no-caps label="Cancelar" @click="resolveConflict('cancel')" />
          <q-btn outline no-caps color="amber-8" label="Pular existentes" @click="resolveConflict('skip')" />
          <q-btn unelevated no-caps color="primary" label="Substituir" @click="resolveConflict('replace')" />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- Download Destination Choice (when no local folder is open and multiple items/folders selected) -->
    <q-dialog v-model="receiveChoiceOpen" persistent>
      <q-card style="min-width: 400px">
        <q-card-section class="q-pb-sm">
          <div class="text-subtitle2 text-weight-bold">Onde salvar os arquivos recebidos?</div>
          <div class="text-body2 q-mt-xs">
            Você selecionou {{ receiveChoiceLabel }} sem uma pasta local aberta.
          </div>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat no-caps label="Cancelar" @click="resolveReceiveChoice('cancel')" />
          <q-btn
            v-if="supportsDirectoryPicker"
            unelevated
            no-caps
            color="positive"
            icon="folder_open"
            label="Escolher Pasta Local"
            @click="resolveReceiveChoice('folder')"
          />
          <q-btn
            unelevated
            no-caps
            color="light-blue-7"
            icon="folder_zip"
            label="Baixar em .ZIP"
            @click="resolveReceiveChoice('zip')"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { useQuasar } from "quasar";

import {
  createAgentFileFolder,
  deleteAgentFiles,
  fetchAgentFileBrowserDefaults,
  fetchAgentFiles,
  FILE_BROWSER_DEFAULT_PAGE_SIZE,
  renameAgentFile,
} from "@/api/agents";
import {
  cancelAgentFileDownload,
  cancelAgentFileUpload,
  checkAgentExistingNames,
} from "@/api/filebrowser";
import { FILE_TRANSFER_DEFAULT_CHUNK_SIZE } from "@/constants/fileTransfer";
import {
  isAbortError as isDownloadAbortError,
  runArchiveDownloadTransfer,
  runFileDownloadTransfer,
} from "@/services/fileTransfer/download";
import {
  isAbortError as isUploadAbortError,
  runFileUploadTransfer,
} from "@/services/fileTransfer/upload";
import type { FileBrowserItem } from "@/types/filebrowser";
import type { TransferAbortIntent } from "@/types/fileTransfer";
import {
  deriveArchiveDownloadName,
  getFileBrowserErrorMessage,
  getListFilesErrorMessage,
  isDuplicateNameError,
  mapApiItemsToFileBrowserItems,
  normalizeAgentListPath,
} from "@/utils/filebrowser";
import { bytes2Human } from "@/utils/format";

// Minimal File System Access API types (works cleanly under TS 5.9 DOM lib)
interface LocalFsHandle {
  kind: "file" | "directory";
  name: string;
}

interface LocalFileHandle extends LocalFsHandle {
  kind: "file";
  getFile(): Promise<File>;
}

interface LocalDirHandle extends LocalFsHandle {
  kind: "directory";
  values(): AsyncIterable<LocalFileHandle | LocalDirHandle>;
  getFileHandle(name: string, options?: { create?: boolean }): Promise<LocalFileHandle>;
  getDirectoryHandle(name: string, options?: { create?: boolean }): Promise<LocalDirHandle>;
  removeEntry(name: string, options?: { recursive?: boolean }): Promise<void>;
}

interface LocalRowItem {
  id: string;
  name: string;
  type: "folder" | "file";
  extension: string;
  typeLabel: string;
  sizeBytes: number;
  modifiedAt: number;
  modifiedLabel: string;
  handle?: LocalFileHandle | LocalDirHandle;
  file?: File;
}

type SortField = "name" | "size" | "type" | "modified";

type JobStatus =
  | "queued"
  | "initializing"
  | "running"
  | "completing"
  | "completed"
  | "failed"
  | "cancelled";

interface TransferJob {
  id: string;
  direction: "upload" | "download";
  kind: "file" | "archive";
  name: string;
  destinationLabel: string;
  status: JobStatus;
  transferredBytes: number;
  totalBytes: number;
  speedLabel: string;
  error: string;
  sessionId?: string;
  // Upload payload
  file?: File;
  remoteDestDir?: string;
  conflictPolicy?: "skip" | "replace";
  // Download payload
  remoteSourcePath?: string;
  archivePaths?: string[];
  localDestDirHandle?: LocalDirHandle | null;
  // Speed tracking
  startedAtMs?: number;
}

interface EventLogEntry {
  id: number;
  time: string;
  level: "info" | "success" | "warning" | "error";
  message: string;
}

interface PathStackNode {
  name: string;
  handle: LocalDirHandle;
}

const props = defineProps<{
  modelValue: boolean;
  minimized: boolean;
  agentId: string;
  hostname: string;
  platform: string;
  meshFileUrl?: string;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", value: boolean): void;
  (e: "update:minimized", value: boolean): void;
  (e: "update:activeCount", value: number): void;
  (e: "closed"): void;
}>();

const $q = useQuasar();

// Keep toast notifications at bottom-right so the modal title bar & window controls are never covered
function notifySuccess(message: string) {
  $q.notify({ type: "positive", message, position: "bottom-right", timeout: 3800 });
}
function notifyWarning(message: string) {
  $q.notify({ type: "warning", message, position: "bottom-right", timeout: 5500 });
}
function notifyError(message: string) {
  $q.notify({ type: "negative", message, position: "bottom-right", timeout: 7000 });
}

function stripDiacritics(val: string): string {
  return val.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
}

function resolveKnownWindowsJunction(rawPath: string): string | null {
  if (!isWindows.value || !rawPath) return null;
  const norm = normalizeAgentListPath(rawPath, "windows").replace(/\\+$/, "");
  const rootMatch = /^([A-Za-z]:)\\(.+)$/.exec(norm);
  if (!rootMatch) return null;
  const drive = rootMatch[1];
  const restClean = stripDiacritics(rootMatch[2].trim().toLowerCase());
  if (restClean === "documents and settings") return `${drive}\\Users`;
  if (restClean === "arquivos de programas") return `${drive}\\Program Files`;
  if (restClean === "arquivos de programas (x86)") return `${drive}\\Program Files (x86)`;
  const usersMatch = /^users\\(.+)$/i.exec(restClean);
  if (usersMatch) {
    const sub = usersMatch[1].trim();
    if (sub === "all users" || sub === "todos os usuarios") return `${drive}\\ProgramData`;
    if (sub === "default user" || sub === "usuario padrao") return `${drive}\\Users\\Default`;
  }
  return null;
}

function prepareArchivePaths(rawPaths: string[]): {
  paths: string[];
  replaced: Array<{ from: string; to: string }>;
} {
  const seen = new Set<string>();
  const out: string[] = [];
  const replaced: Array<{ from: string; to: string }> = [];
  for (const p of rawPaths) {
    const target = resolveKnownWindowsJunction(p) || p;
    if (target !== p) {
      replaced.push({ from: p, to: target });
    }
    const key = isWindows.value ? target.replace(/\\+$/, "").toLowerCase() : target;
    if (!seen.has(key)) {
      seen.add(key);
      out.push(target);
    }
  }
  return { paths: out, replaced };
}

function extractSymlinkPathFromError(msg: string): string | null {
  const m = /symbolic links cannot be archived:\s*(.+?)\.?$/i.exec(msg.trim());
  return m && m[1] ? m[1].trim() : null;
}

function formatFriendlyTransferError(raw: string): string {
  const msg = (raw || "").trim();
  if (/symbolic links cannot be archived/i.test(msg)) {
    return `${msg} — Link simbólico/atalho do Windows não pode ser compactado diretamente. Use o destino real (ex.: C:\\Users\\Default ou C:\\ProgramData).`;
  }
  if (/archive exceeds maximum size/i.test(msg)) {
    return "A pasta excede o limite de compactação ZIP (4 GB). Abra a pasta e transfira subpastas ou arquivos menores.";
  }
  if (/archive exceeds maximum file count/i.test(msg)) {
    return "A pasta excede o limite de 10.000 arquivos no ZIP. Abra a pasta e transfira subpastas menores.";
  }
  if (/path is a symlink/i.test(msg)) {
    return "Este item é um link simbólico/atalho do sistema. Abra a pasta de destino real para transferir o arquivo.";
  }
  if (/permission denied/i.test(msg)) {
    return "Acesso negado pelo sistema operacional neste arquivo ou pasta.";
  }
  if (/path not found/i.test(msg)) {
    return "Arquivo ou pasta não encontrado no computador remoto.";
  }
  return msg || "Falha ao transferir arquivo.";
}

// Feature detection for native folder browsing (Edge/Chrome on HTTPS)
const supportsDirectoryPicker = computed(() => {
  if (typeof window === "undefined") return false;
  return (
    window.isSecureContext &&
    typeof (window as unknown as { showDirectoryPicker?: unknown }).showDirectoryPicker === "function"
  );
});

const isWindows = computed(() => (props.platform || "windows").toLowerCase() === "windows");
const pathSep = computed<"\\" | "/">(() => (isWindows.value ? "\\" : "/"));
const platformLabel = computed(() => {
  const p = (props.platform || "").toLowerCase();
  if (p === "windows") return "Windows";
  if (p === "darwin") return "macOS";
  if (p === "linux") return "Linux";
  return p || "Desconhecido";
});

// Window drag & maximize state
const windowRef = ref<HTMLElement | null>(null);
const isMaximized = ref(false);
const dragOffset = ref<{ x: number; y: number }>({ x: 0, y: 0 });
let dragging = false;
let dragStartX = 0;
let dragStartY = 0;
let dragOriginX = 0;
let dragOriginY = 0;

const windowPositionStyle = computed(() => {
  if (isMaximized.value) return undefined;
  return {
    transform: `translate(${dragOffset.value.x}px, ${dragOffset.value.y}px)`,
  };
});

function startDrag(ev: PointerEvent) {
  if (isMaximized.value || ev.button !== 0) return;
  dragging = true;
  dragStartX = ev.clientX;
  dragStartY = ev.clientY;
  dragOriginX = dragOffset.value.x;
  dragOriginY = dragOffset.value.y;
  window.addEventListener("pointermove", onDragMove);
  window.addEventListener("pointerup", stopDrag);
}

function onDragMove(ev: PointerEvent) {
  if (!dragging) return;
  const maxX = Math.max(0, Math.floor(window.innerWidth * 0.42));
  const maxY = Math.max(0, Math.floor(window.innerHeight * 0.35));
  const nx = Math.max(-maxX, Math.min(maxX, dragOriginX + (ev.clientX - dragStartX)));
  const ny = Math.max(-maxY, Math.min(maxY, dragOriginY + (ev.clientY - dragStartY)));
  dragOffset.value = { x: nx, y: ny };
}

function stopDrag() {
  dragging = false;
  window.removeEventListener("pointermove", onDragMove);
  window.removeEventListener("pointerup", stopDrag);
}

function toggleMaximize() {
  isMaximized.value = !isMaximized.value;
  if (isMaximized.value) dragOffset.value = { x: 0, y: 0 };
}

function closeWindow() {
  emit("update:minimized", false);
  emit("update:modelValue", false);
  emit("closed");
}

function onWindowKeydown(ev: KeyboardEvent) {
  if (ev.key === "Escape") {
    if (
      newFolderModalOpen.value ||
      renameModalOpen.value ||
      deleteConfirmOpen.value ||
      conflictDialogOpen.value ||
      receiveChoiceOpen.value
    ) {
      return;
    }
    emit("update:minimized", true);
  }
}

// Remote capability / init state
const defaultsLoading = ref(false);
const remoteMode = ref<"unknown" | "new" | "legacy" | "denied">("unknown");
const remoteInitError = ref("");
const legacyMode = computed(() => remoteMode.value === "legacy");

// Local pane state
const quickFilesInputRef = ref<HTMLInputElement | null>(null);
const localRootHandle = ref<LocalDirHandle | null>(null);
const localPathStack = ref<PathStackNode[]>([]);
const localHistory = ref<PathStackNode[][]>([]);
const localHistoryIndex = ref(-1);
const localRows = ref<LocalRowItem[]>([]);
const localStagedFiles = ref<File[]>([]);
const localLoading = ref(false);
const localSearch = ref("");
const localSelectedIds = ref<Set<string>>(new Set());
const localLastAnchorIdx = ref<number | null>(null);
const localSort = ref<{ field: SortField; asc: boolean }>({ field: "name", asc: true });
const localDragOver = ref(false);

const localDirHandle = computed<LocalDirHandle | null>(() => {
  if (localPathStack.value.length === 0) return null;
  return localPathStack.value[localPathStack.value.length - 1].handle;
});

const localDisplayPath = computed(() => {
  if (localPathStack.value.length === 0) return "";
  return localPathStack.value.map((n) => n.name).join("\\");
});

// Remote pane state
const remoteCurrentPath = ref("");
const remotePathInput = ref("");
const remoteHistory = ref<string[]>([]);
const remoteHistoryIndex = ref(-1);
const remoteRows = ref<FileBrowserItem[]>([]);
const remoteLoading = ref(false);
const remoteLoadingMore = ref(false);
const remoteBusy = ref(false);
const remoteError = ref("");
const remotePage = ref(1);
const remoteHasMore = ref(false);
const remoteTotal = ref(0);
const remoteSearch = ref("");
const remoteSelectedIds = ref<Set<string>>(new Set());
const remoteLastAnchorIdx = ref<number | null>(null);
const remoteSort = ref<{ field: SortField; asc: boolean }>({ field: "name", asc: true });
const remoteDragOver = ref(false);
let remoteLoadSeq = 0;

// Bottom queue & event log
const bottomTab = ref<"queue" | "log">("queue");
const jobs = ref<TransferJob[]>([]);
const eventLog = ref<EventLogEntry[]>([]);
const logScrollRef = ref<HTMLElement | null>(null);
let logSeq = 0;
let jobSeq = 0;
let uploadRunnerActive = false;
let downloadRunnerActive = false;
const abortControllers = new Map<string, AbortController>();
const abortIntents = new Map<string, TransferAbortIntent>();

// Dialog states
const newFolderModalOpen = ref(false);
const newFolderTarget = ref<"local" | "remote">("remote");
const newFolderName = ref("");

const renameModalOpen = ref(false);
const renameTargetItem = ref<FileBrowserItem | null>(null);
const renameNewName = ref("");

const deleteConfirmOpen = ref(false);
const deleteTarget = ref<"local" | "remote">("remote");
const deleteCount = computed(() =>
  deleteTarget.value === "local" ? localSelectedIds.value.size : remoteSelectedIds.value.size,
);

const conflictDialogOpen = ref(false);
const conflictMessage = ref("");
const conflictNames = ref<string[]>([]);
let conflictResolver: ((choice: "replace" | "skip" | "cancel") => void) | null = null;

const receiveChoiceOpen = ref(false);
const receiveChoiceLabel = ref("");
let receiveChoiceResolver: ((choice: "folder" | "zip" | "cancel") => void) | null = null;

// Helpers
function nowTimeLabel(): string {
  const d = new Date();
  return d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function addLog(level: EventLogEntry["level"], message: string) {
  eventLog.value.push({ id: ++logSeq, time: nowTimeLabel(), level, message });
  if (eventLog.value.length > 300) {
    eventLog.value.splice(0, eventLog.value.length - 300);
  }
  nextTick(() => {
    if (logScrollRef.value) {
      logScrollRef.value.scrollTop = logScrollRef.value.scrollHeight;
    }
  });
}

function formatSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes === 0) return "0 B";
  return bytes2Human(bytes);
}

function formatSpeed(bytesDone: number, startedAtMs?: number): string {
  if (!startedAtMs || bytesDone <= 0) return "";
  const elapsedSec = (Date.now() - startedAtMs) / 1000;
  if (elapsedSec < 0.3) return "";
  return `${bytes2Human(bytesDone / elapsedSec)}/s`;
}

function fileExtension(name: string): string {
  const idx = name.lastIndexOf(".");
  if (idx <= 0 || idx === name.length - 1) return "";
  return name.slice(idx + 1).toLowerCase();
}

function fileIcon(ext?: string): string {
  const e = (ext || "").toLowerCase();
  if (["pdf"].includes(e)) return "picture_as_pdf";
  if (["png", "jpg", "jpeg", "gif", "bmp", "webp", "svg"].includes(e)) return "image";
  if (["zip", "rar", "7z", "tar", "gz"].includes(e)) return "folder_zip";
  if (["exe", "msi", "bat", "ps1", "cmd", "sh"].includes(e)) return "terminal";
  if (["xls", "xlsx", "csv"].includes(e)) return "table_chart";
  if (["doc", "docx", "txt", "md", "log", "rtf"].includes(e)) return "description";
  return "insert_drive_file";
}

function joinRemotePath(dir: string, name: string): string {
  const sep = pathSep.value;
  const cleanDir = dir.trim();
  if (!cleanDir) return name;
  return cleanDir.endsWith(sep) ? `${cleanDir}${name}` : `${cleanDir}${sep}${name}`;
}

function getRemoteParentPath(raw: string): string {
  const p = normalizeAgentListPath(raw, props.platform || "windows");
  if (!p) return "";
  if (isWindows.value) {
    if (/^[A-Za-z]:\\$/.test(p)) return p;
    if (p.startsWith("\\\\")) {
      const noTrail = p.replace(/\\+$/, "");
      const parts = noTrail.slice(2).split("\\").filter(Boolean);
      if (parts.length <= 2) return noTrail;
      return `\\\\${parts.slice(0, -1).join("\\")}`;
    }
    const parts = p.replace(/\\+$/, "").split("\\").filter(Boolean);
    if (parts.length <= 1) return `${parts[0] || "C:"}\\`;
    if (parts.length === 2 && /^[A-Za-z]:$/.test(parts[0])) return `${parts[0]}\\`;
    return parts.slice(0, -1).join("\\");
  }
  if (p === "/") return "/";
  const parts = p.replace(/\/+$/, "").split("/").filter(Boolean);
  if (parts.length <= 1) return "/";
  return "/" + parts.slice(0, -1).join("/");
}

const canGoRemoteUp = computed(() => {
  const cur = remoteCurrentPath.value.trim();
  if (!cur) return false;
  return getRemoteParentPath(cur).toLowerCase() !== cur.toLowerCase();
});

const remoteShortcuts = computed(() => {
  if (isWindows.value) {
    return [
      { label: "Pasta Padrão (Pública)", path: "", icon: "home" },
      { label: "Disco C:\\", path: "C:\\", icon: "storage" },
      { label: "Disco D:\\", path: "D:\\", icon: "storage" },
      { label: "Disco E:\\", path: "E:\\", icon: "storage" },
      { label: "Disco F:\\", path: "F:\\", icon: "storage" },
      { label: "Usuários (C:\\Users)", path: "C:\\Users", icon: "group" },
      { label: "Usuário Padrão (C:\\Users\\Default)", path: "C:\\Users\\Default", icon: "person_outline" },
      { label: "Área de Trabalho Pública", path: "C:\\Users\\Public\\Desktop", icon: "desktop_windows" },
      { label: "Downloads Públicos", path: "C:\\Users\\Public\\Downloads", icon: "download" },
      { label: "ProgramData (Todos os Usuários)", path: "C:\\ProgramData", icon: "folder_special" },
      { label: "Arquivos de Programas", path: "C:\\Program Files", icon: "apps" },
      { label: "Arquivos de Programas (x86)", path: "C:\\Program Files (x86)", icon: "apps" },
      { label: "Windows (C:\\Windows)", path: "C:\\Windows", icon: "settings_applications" },
      { label: "System32", path: "C:\\Windows\\System32", icon: "memory" },
      { label: "C:\\Temp", path: "C:\\Temp", icon: "folder" },
      { label: "C:\\Windows\\Temp", path: "C:\\Windows\\Temp", icon: "folder" },
    ];
  }
  return [
    { label: "Raiz (/)", path: "/", icon: "storage" },
    { label: "Home (/home)", path: "/home", icon: "home" },
    { label: "Temp (/tmp)", path: "/tmp", icon: "folder" },
    ...(platformLabel.value === "macOS" ? [{ label: "Users (/Users)", path: "/Users", icon: "group" }] : []),
  ];
});

// Sorting & Filtering
function toggleSort(side: "local" | "remote", field: SortField) {
  const target = side === "local" ? localSort : remoteSort;
  if (target.value.field === field) {
    target.value = { field, asc: !target.value.asc };
  } else {
    target.value = { field, asc: field !== "modified" && field !== "size" };
  }
}

const filteredLocalRows = computed(() => {
  const q = (localSearch.value || "").trim().toLowerCase();
  let list = q ? localRows.value.filter((r) => r.name.toLowerCase().includes(q)) : [...localRows.value];
  const { field, asc } = localSort.value;
  list.sort((a, b) => {
    if (a.type !== b.type) return a.type === "folder" ? -1 : 1;
    let cmp = 0;
    if (field === "name") cmp = a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: "base" });
    else if (field === "size") cmp = (a.sizeBytes || 0) - (b.sizeBytes || 0);
    else if (field === "type") cmp = a.typeLabel.localeCompare(b.typeLabel, undefined, { sensitivity: "base" });
    else cmp = (a.modifiedAt || 0) - (b.modifiedAt || 0);
    return asc ? cmp : -cmp;
  });
  return list;
});

const filteredRemoteRows = computed(() => {
  const q = (remoteSearch.value || "").trim().toLowerCase();
  let list = q ? remoteRows.value.filter((r) => r.name.toLowerCase().includes(q)) : [...remoteRows.value];
  const { field, asc } = remoteSort.value;
  list.sort((a, b) => {
    if (a.type !== b.type) return a.type === "folder" ? -1 : 1;
    let cmp = 0;
    if (field === "name") cmp = a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: "base" });
    else if (field === "size") cmp = (a.sizeBytes || 0) - (b.sizeBytes || 0);
    else if (field === "type") {
      const ta = a.type === "folder" ? "Pasta de arquivos" : (a.extension || "Arquivo").toUpperCase();
      const tb = b.type === "folder" ? "Pasta de arquivos" : (b.extension || "Arquivo").toUpperCase();
      cmp = ta.localeCompare(tb, undefined, { sensitivity: "base" });
    } else {
      cmp = (a.modifiedAt || 0) - (b.modifiedAt || 0);
    }
    return asc ? cmp : -cmp;
  });
  return list;
});

// Selection computed
const allLocalSelected = computed(
  () => filteredLocalRows.value.length > 0 && filteredLocalRows.value.every((r) => localSelectedIds.value.has(r.id)),
);
const someLocalSelected = computed(
  () => !allLocalSelected.value && filteredLocalRows.value.some((r) => localSelectedIds.value.has(r.id)),
);
const allRemoteSelected = computed(
  () => filteredRemoteRows.value.length > 0 && filteredRemoteRows.value.every((r) => remoteSelectedIds.value.has(r.id)),
);
const someRemoteSelected = computed(
  () => !allRemoteSelected.value && filteredRemoteRows.value.some((r) => remoteSelectedIds.value.has(r.id)),
);

const canSendToRemote = computed(
  () =>
    !legacyMode.value &&
    remoteMode.value === "new" &&
    localSelectedIds.value.size > 0 &&
    remoteCurrentPath.value.trim().length > 0,
);
const canReceiveFromRemote = computed(
  () => !legacyMode.value && remoteMode.value === "new" && remoteSelectedIds.value.size > 0,
);

// Job stats
function isJobActive(status: JobStatus): boolean {
  return status === "initializing" || status === "running" || status === "completing";
}
function isJobTerminal(status: JobStatus): boolean {
  return status === "completed" || status === "failed" || status === "cancelled";
}

const activeJobsCount = computed(() => jobs.value.filter((j) => isJobActive(j.status) || j.status === "queued").length);
const completedJobsCount = computed(() => jobs.value.filter((j) => j.status === "completed").length);
const finishedJobsCount = computed(() => jobs.value.filter((j) => isJobTerminal(j.status)).length);
const totalBytesPlanned = computed(() => jobs.value.reduce((s, j) => s + (j.totalBytes || 0), 0));
const totalBytesDone = computed(() =>
  jobs.value.reduce((s, j) => s + (j.status === "completed" ? j.totalBytes || j.transferredBytes : j.transferredBytes), 0),
);

watch(activeJobsCount, (n) => {
  emit("update:activeCount", n);
});

function jobProgressColor(status: JobStatus): string {
  if (status === "completed") return "positive";
  if (status === "failed") return "negative";
  if (status === "cancelled") return "grey-6";
  return "light-blue-5";
}
function jobBadgeColor(status: JobStatus): string {
  if (status === "completed") return "positive";
  if (status === "failed") return "negative";
  if (status === "cancelled") return "grey-7";
  if (status === "queued") return "blue-grey-6";
  return "light-blue-7";
}
function jobStatusLabel(job: TransferJob): string {
  if (job.status === "queued") return "Na fila";
  if (job.status === "initializing") return "Preparando...";
  if (job.status === "running") return job.direction === "upload" ? "Enviando..." : "Recebendo...";
  if (job.status === "completing") return "Finalizando...";
  if (job.status === "completed") return "Concluído";
  if (job.status === "cancelled") return "Cancelado";
  return "Erro";
}
function logIcon(level: EventLogEntry["level"]): string {
  if (level === "success") return "check_circle";
  if (level === "warning") return "warning";
  if (level === "error") return "error";
  return "info";
}
function logColor(level: EventLogEntry["level"]): string {
  if (level === "success") return "positive";
  if (level === "warning") return "amber-7";
  if (level === "error") return "negative";
  return "light-blue-5";
}

// Local directory browsing
async function pickLocalDirectory(): Promise<LocalDirHandle | null> {
  const picker = (
    window as unknown as {
      showDirectoryPicker?: (opts?: { mode?: "read" | "readwrite" }) => Promise<LocalDirHandle>;
    }
  ).showDirectoryPicker;
  if (typeof picker !== "function") {
    openQuickFilesPicker();
    return null;
  }
  try {
    const handle = await picker({ mode: "readwrite" });
    localRootHandle.value = handle;
    localStagedFiles.value = [];
    const stack: PathStackNode[] = [{ name: handle.name, handle }];
    localPathStack.value = stack;
    localHistory.value = [stack.slice()];
    localHistoryIndex.value = 0;
    await loadLocalHandle(handle);
    addLog("info", `Pasta local aberta: ${handle.name}`);
    return handle;
  } catch (err: unknown) {
    const name = (err as { name?: string })?.name;
    if (name === "AbortError") return null;
    const msg =
      name === "SecurityError"
        ? "O navegador bloqueou acesso direto a essa pasta do sistema. Escolha uma subpasta ou clique em 'Arquivos'."
        : "Não foi possível abrir a pasta local selecionada.";
    notifyWarning(msg);
    addLog("warning", msg);
    return null;
  }
}

async function loadLocalHandle(dir: LocalDirHandle) {
  localLoading.value = true;
  localSelectedIds.value = new Set();
  localLastAnchorIdx.value = null;
  try {
    const items: LocalRowItem[] = [];
    for await (const entry of dir.values()) {
      if (entry.kind === "directory") {
        items.push({
          id: `dir:${entry.name}`,
          name: entry.name,
          type: "folder",
          extension: "",
          typeLabel: "Pasta de arquivos",
          sizeBytes: 0,
          modifiedAt: 0,
          modifiedLabel: "",
          handle: entry,
        });
      } else {
        let sizeBytes = 0;
        let modifiedAt = 0;
        let modifiedLabel = "";
        try {
          const f = await entry.getFile();
          sizeBytes = f.size;
          modifiedAt = f.lastModified;
          modifiedLabel = f.lastModified ? new Date(f.lastModified).toLocaleString("pt-BR") : "";
        } catch {
          // keep defaults if unreadable
        }
        const ext = fileExtension(entry.name);
        items.push({
          id: `file:${entry.name}`,
          name: entry.name,
          type: "file",
          extension: ext,
          typeLabel: ext ? ext.toUpperCase() : "Arquivo",
          sizeBytes,
          modifiedAt,
          modifiedLabel,
          handle: entry,
        });
      }
    }
    localRows.value = items;
  } catch (err) {
    notifyError("Erro ao ler o conteúdo da pasta local.");
    addLog("error", `Erro ao ler pasta local: ${String(err)}`);
  } finally {
    localLoading.value = false;
  }
}

function rebuildStagedLocalRows() {
  localRows.value = localStagedFiles.value.map((f, i) => {
    const ext = fileExtension(f.name);
    return {
      id: `staged:${i}:${f.name}:${f.size}:${f.lastModified}`,
      name: f.name,
      type: "file",
      extension: ext,
      typeLabel: ext ? ext.toUpperCase() : "Arquivo",
      sizeBytes: f.size,
      modifiedAt: f.lastModified,
      modifiedLabel: f.lastModified ? new Date(f.lastModified).toLocaleString("pt-BR") : "",
      file: f,
    };
  });
}

function openQuickFilesPicker() {
  if (quickFilesInputRef.value) {
    quickFilesInputRef.value.value = "";
    quickFilesInputRef.value.click();
  }
}

function onQuickFilesPicked(ev: Event) {
  const input = ev.target as HTMLInputElement;
  const files = Array.from(input.files || []);
  if (files.length === 0) return;
  localRootHandle.value = null;
  localPathStack.value = [];
  localHistory.value = [];
  localHistoryIndex.value = -1;
  localStagedFiles.value = [...localStagedFiles.value, ...files];
  rebuildStagedLocalRows();
  const nextSel = new Set(localSelectedIds.value);
  for (const r of localRows.value) {
    if (files.some((f) => r.file === f)) nextSel.add(r.id);
  }
  localSelectedIds.value = nextSel;
  addLog("info", `${files.length} arquivo(s) adicionado(s) na lista local.`);
}

async function refreshLocal() {
  if (localDirHandle.value) {
    await loadLocalHandle(localDirHandle.value);
  } else {
    rebuildStagedLocalRows();
  }
}

async function goLocalHome() {
  if (!localRootHandle.value) return;
  const stack: PathStackNode[] = [{ name: localRootHandle.value.name, handle: localRootHandle.value }];
  localPathStack.value = stack;
  localHistory.value = localHistory.value.slice(0, localHistoryIndex.value + 1);
  localHistory.value.push(stack.slice());
  localHistoryIndex.value = localHistory.value.length - 1;
  await loadLocalHandle(localRootHandle.value);
}

async function goLocalBack() {
  if (localHistoryIndex.value <= 0) return;
  localHistoryIndex.value -= 1;
  const stack = localHistory.value[localHistoryIndex.value].slice();
  localPathStack.value = stack;
  await loadLocalHandle(stack[stack.length - 1].handle);
}

async function goLocalUp() {
  if (localPathStack.value.length <= 1) return;
  const stack = localPathStack.value.slice(0, -1);
  localPathStack.value = stack;
  localHistory.value = localHistory.value.slice(0, localHistoryIndex.value + 1);
  localHistory.value.push(stack.slice());
  localHistoryIndex.value = localHistory.value.length - 1;
  await loadLocalHandle(stack[stack.length - 1].handle);
}

async function openLocalFolder(row: LocalRowItem) {
  if (row.type !== "folder" || !row.handle || row.handle.kind !== "directory") return;
  const stack = [...localPathStack.value, { name: row.name, handle: row.handle }];
  localPathStack.value = stack;
  localHistory.value = localHistory.value.slice(0, localHistoryIndex.value + 1);
  localHistory.value.push(stack.slice());
  localHistoryIndex.value = localHistory.value.length - 1;
  await loadLocalHandle(row.handle);
}

function onLocalDragLeave(ev: DragEvent) {
  if (ev.currentTarget === ev.target) localDragOver.value = false;
}

function onLocalDrop(ev: DragEvent) {
  localDragOver.value = false;
  const files = Array.from(ev.dataTransfer?.files || []);
  if (files.length === 0) return;
  if (localDirHandle.value) {
    // Stage and immediately upload? No — safer to add to staged view or ask; stage keeps left pane consistent
    localRootHandle.value = null;
    localPathStack.value = [];
    localHistory.value = [];
    localHistoryIndex.value = -1;
    localStagedFiles.value = [...files];
  } else {
    localStagedFiles.value = [...localStagedFiles.value, ...files];
  }
  rebuildStagedLocalRows();
  localSelectedIds.value = new Set(localRows.value.map((r) => r.id));
  addLog("info", `${files.length} arquivo(s) solto(s) no painel local.`);
}

// Local selection
function toggleLocalRow(id: string) {
  const next = new Set(localSelectedIds.value);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  localSelectedIds.value = next;
}

function toggleSelectAllLocal() {
  if (allLocalSelected.value) {
    localSelectedIds.value = new Set();
  } else {
    localSelectedIds.value = new Set(filteredLocalRows.value.map((r) => r.id));
  }
}

function onLocalRowClick(row: LocalRowItem, idx: number, ev: MouseEvent) {
  const next = new Set(ev.ctrlKey || ev.metaKey ? localSelectedIds.value : []);
  if (ev.shiftKey && localLastAnchorIdx.value !== null) {
    const start = Math.min(localLastAnchorIdx.value, idx);
    const end = Math.max(localLastAnchorIdx.value, idx);
    for (let i = start; i <= end; i++) {
      next.add(filteredLocalRows.value[i].id);
    }
  } else if (ev.ctrlKey || ev.metaKey) {
    if (next.has(row.id)) next.delete(row.id);
    else next.add(row.id);
    localLastAnchorIdx.value = idx;
  } else {
    next.add(row.id);
    localLastAnchorIdx.value = idx;
  }
  localSelectedIds.value = next;
}

function onLocalRowDblClick(row: LocalRowItem) {
  if (row.type === "folder") {
    void openLocalFolder(row);
  }
}

// Remote browsing
async function initRemoteBrowser(forceRetry = false) {
  if (remoteMode.value === "new" && !forceRetry) {
    return;
  }
  defaultsLoading.value = true;
  remoteInitError.value = "";
  try {
    const data = await fetchAgentFileBrowserDefaults(props.agentId);
    const wantsNew = data?.file_browser_mode === "new";
    const supportsNew = data?.supports_new_file_browser === true;
    if (wantsNew && supportsNew) {
      remoteMode.value = "new";
      addLog("info", `Conectado a ${props.hostname || props.agentId} (Transferência Nativa).`);
      await loadRemoteDir("", { resetHistory: true });
    } else {
      remoteMode.value = "legacy";
      remoteInitError.value = !supportsNew
        ? "Este agente é anterior à v2.12.0 — usando o gerenciador de arquivos legado do MeshCentral."
        : "Modo legado do File Browser ativo nas configurações do Tactical.";
      addLog("warning", remoteInitError.value);
    }
  } catch (err: unknown) {
    const status = (err as { response?: { status?: number } })?.response?.status;
    if (status === 403) {
      remoteMode.value = "denied";
      remoteInitError.value = "Seu usuário não tem permissão para usar o gerenciador de arquivos.";
      addLog("error", remoteInitError.value);
    } else {
      remoteMode.value = "legacy";
      remoteInitError.value = getFileBrowserErrorMessage(
        err,
        "Não foi possível inicializar o modo duplo painel; abrindo fallback MeshCentral.",
      );
      addLog("warning", remoteInitError.value);
    }
  } finally {
    defaultsLoading.value = false;
  }
}

async function loadRemoteDir(
  path: string,
  opts: { resetHistory?: boolean; preserveHistory?: boolean } = {},
) {
  const seq = ++remoteLoadSeq;
  remoteLoading.value = true;
  remoteError.value = "";
  remoteSelectedIds.value = new Set();
  remoteLastAnchorIdx.value = null;

  try {
    const targetPath = path.trim()
      ? normalizeAgentListPath(path, props.platform || "windows")
      : "";
    const data = await fetchAgentFiles(
      props.agentId,
      targetPath,
      1,
      FILE_BROWSER_DEFAULT_PAGE_SIZE,
      props.platform || "windows",
      "",
    );
    if (seq !== remoteLoadSeq) return;

    const resolved = (data?.path || targetPath || "").trim();
    if (!resolved) throw new Error("O agente não retornou um diretório válido.");

    remoteCurrentPath.value = resolved;
    remotePathInput.value = resolved;
    remoteRows.value = mapApiItemsToFileBrowserItems(data?.items ?? [], props.platform || "windows");
    remotePage.value = Number(data?.page || 1);
    remoteHasMore.value = Boolean(data?.has_more);
    remoteTotal.value = Number(data?.total ?? remoteRows.value.length);

    if (opts.resetHistory || remoteHistory.value.length === 0) {
      remoteHistory.value = [resolved];
      remoteHistoryIndex.value = 0;
    } else if (!opts.preserveHistory) {
      const prev = remoteHistory.value[remoteHistoryIndex.value];
      if (!prev || prev.toLowerCase() !== resolved.toLowerCase()) {
        remoteHistory.value = remoteHistory.value.slice(0, remoteHistoryIndex.value + 1);
        remoteHistory.value.push(resolved);
        remoteHistoryIndex.value = remoteHistory.value.length - 1;
      }
    }
  } catch (err) {
    if (seq !== remoteLoadSeq) return;
    remoteError.value = getListFilesErrorMessage(err);
    addLog("error", `Erro ao listar '${path || "raiz"}': ${remoteError.value}`);
  } finally {
    if (seq === remoteLoadSeq) remoteLoading.value = false;
  }
}

async function loadMoreRemote() {
  if (remoteLoading.value || remoteLoadingMore.value || !remoteHasMore.value) return;
  remoteLoadingMore.value = true;
  try {
    const nextPage = remotePage.value + 1;
    const data = await fetchAgentFiles(
      props.agentId,
      remoteCurrentPath.value,
      nextPage,
      FILE_BROWSER_DEFAULT_PAGE_SIZE,
      props.platform || "windows",
      "",
    );
    const mapped = mapApiItemsToFileBrowserItems(data?.items ?? [], props.platform || "windows");
    const existingIds = new Set(remoteRows.value.map((r) => r.id));
    for (const item of mapped) {
      if (!existingIds.has(item.id)) remoteRows.value.push(item);
    }
    remotePage.value = Number(data?.page || nextPage);
    remoteHasMore.value = Boolean(data?.has_more);
    remoteTotal.value = Number(data?.total ?? remoteRows.value.length);
  } catch (err) {
    notifyError(getListFilesErrorMessage(err));
  } finally {
    remoteLoadingMore.value = false;
  }
}

function navigateRemote(path: string) {
  remoteSearch.value = "";
  void loadRemoteDir(path);
}

function goRemoteBack() {
  if (remoteHistoryIndex.value <= 0) return;
  remoteHistoryIndex.value -= 1;
  void loadRemoteDir(remoteHistory.value[remoteHistoryIndex.value], { preserveHistory: true });
}

function goRemoteForward() {
  if (remoteHistoryIndex.value >= remoteHistory.value.length - 1) return;
  remoteHistoryIndex.value += 1;
  void loadRemoteDir(remoteHistory.value[remoteHistoryIndex.value], { preserveHistory: true });
}

function goRemoteUp() {
  if (!canGoRemoteUp.value) return;
  void loadRemoteDir(getRemoteParentPath(remoteCurrentPath.value));
}

function onRemoteDragOver() {
  if (!legacyMode.value && remoteCurrentPath.value) {
    remoteDragOver.value = true;
  }
}

function onRemoteDragLeave(ev: DragEvent) {
  if (ev.currentTarget === ev.target) remoteDragOver.value = false;
}

async function onRemoteDrop(ev: DragEvent) {
  remoteDragOver.value = false;
  if (legacyMode.value || !remoteCurrentPath.value) return;
  const files = Array.from(ev.dataTransfer?.files || []);
  if (files.length === 0) return;
  await enqueueUploadsForFolder(
    files.map((file) => ({ file, destDir: remoteCurrentPath.value })),
    true,
  );
}

// Remote selection
function toggleRemoteRow(id: string) {
  const next = new Set(remoteSelectedIds.value);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  remoteSelectedIds.value = next;
}

function toggleSelectAllRemote() {
  if (allRemoteSelected.value) {
    remoteSelectedIds.value = new Set();
  } else {
    remoteSelectedIds.value = new Set(filteredRemoteRows.value.map((r) => r.id));
  }
}

function onRemoteRowClick(row: FileBrowserItem, idx: number, ev: MouseEvent) {
  const next = new Set(ev.ctrlKey || ev.metaKey ? remoteSelectedIds.value : []);
  if (ev.shiftKey && remoteLastAnchorIdx.value !== null) {
    const start = Math.min(remoteLastAnchorIdx.value, idx);
    const end = Math.max(remoteLastAnchorIdx.value, idx);
    for (let i = start; i <= end; i++) {
      next.add(filteredRemoteRows.value[i].id);
    }
  } else if (ev.ctrlKey || ev.metaKey) {
    if (next.has(row.id)) next.delete(row.id);
    else next.add(row.id);
    remoteLastAnchorIdx.value = idx;
  } else {
    next.add(row.id);
    remoteLastAnchorIdx.value = idx;
  }
  remoteSelectedIds.value = next;
}

function onRemoteRowDblClick(row: FileBrowserItem) {
  if (row.type === "folder") {
    const realTarget = resolveKnownWindowsJunction(row.path);
    if (realTarget) {
      addLog("info", `Atalho do Windows '${row.name}' redirecionado para '${realTarget}'.`);
      navigateRemote(realTarget);
      return;
    }
    navigateRemote(row.path);
  }
}

// Dialog helpers
function askConflict(message: string, names: string[]): Promise<"replace" | "skip" | "cancel"> {
  conflictMessage.value = message;
  conflictNames.value = names;
  conflictDialogOpen.value = true;
  return new Promise((resolve) => {
    conflictResolver = resolve;
  });
}

function resolveConflict(choice: "replace" | "skip" | "cancel") {
  conflictDialogOpen.value = false;
  const r = conflictResolver;
  conflictResolver = null;
  r?.(choice);
}

function askReceiveChoice(label: string): Promise<"folder" | "zip" | "cancel"> {
  receiveChoiceLabel.value = label;
  receiveChoiceOpen.value = true;
  return new Promise((resolve) => {
    receiveChoiceResolver = resolve;
  });
}

function resolveReceiveChoice(choice: "folder" | "zip" | "cancel") {
  receiveChoiceOpen.value = false;
  const r = receiveChoiceResolver;
  receiveChoiceResolver = null;
  r?.(choice);
}

// Create folder / Rename / Delete
function openNewFolderDialog(target: "local" | "remote") {
  newFolderTarget.value = target;
  newFolderName.value = "";
  newFolderModalOpen.value = true;
}

async function submitNewFolder() {
  const name = newFolderName.value.trim();
  if (!name) return;
  if (newFolderTarget.value === "local") {
    if (!localDirHandle.value) return;
    try {
      await localDirHandle.value.getDirectoryHandle(name, { create: true });
      newFolderModalOpen.value = false;
      addLog("success", `Pasta local criada: ${name}`);
      await refreshLocal();
    } catch (err) {
      notifyError("Não foi possível criar a pasta local.");
      addLog("error", `Erro ao criar pasta local '${name}': ${String(err)}`);
    }
    return;
  }
  remoteBusy.value = true;
  try {
    await createAgentFileFolder(props.agentId, remoteCurrentPath.value, name, props.platform || "windows");
    newFolderModalOpen.value = false;
    notifySuccess(`Pasta "${name}" criada no computador remoto.`);
    addLog("success", `Pasta remota criada: ${joinRemotePath(remoteCurrentPath.value, name)}`);
    await loadRemoteDir(remoteCurrentPath.value, { preserveHistory: true });
  } catch (err) {
    const msg = getFileBrowserErrorMessage(err, "Erro ao criar pasta remota.");
    notifyError(msg);
    addLog("error", `Erro ao criar pasta remota '${name}': ${msg}`);
  } finally {
    remoteBusy.value = false;
  }
}

function openRemoteRenameDialog() {
  if (remoteSelectedIds.value.size !== 1) return;
  const id = Array.from(remoteSelectedIds.value)[0];
  const item = remoteRows.value.find((r) => r.id === id);
  if (!item) return;
  renameTargetItem.value = item;
  renameNewName.value = item.name;
  renameModalOpen.value = true;
}

async function submitRemoteRename() {
  const item = renameTargetItem.value;
  const newName = renameNewName.value.trim();
  if (!item || !newName || newName === item.name) {
    renameModalOpen.value = false;
    return;
  }
  remoteBusy.value = true;
  try {
    await renameAgentFile(props.agentId, item.path, newName, props.platform || "windows");
    renameModalOpen.value = false;
    notifySuccess(`Renomeado para "${newName}".`);
    addLog("success", `Renomeado no remoto: ${item.name} → ${newName}`);
    await loadRemoteDir(remoteCurrentPath.value, { preserveHistory: true });
  } catch (err) {
    const msg = getFileBrowserErrorMessage(err, "Erro ao renomear item remoto.");
    notifyError(msg);
    addLog("error", `Erro ao renomear '${item.name}': ${msg}`);
  } finally {
    remoteBusy.value = false;
  }
}

function confirmDelete(target: "local" | "remote") {
  deleteTarget.value = target;
  deleteConfirmOpen.value = true;
}

async function executeDelete() {
  if (deleteTarget.value === "local") {
    const selected = localRows.value.filter((r) => localSelectedIds.value.has(r.id));
    if (!localRootHandle.value) {
      const filesToDrop = new Set(selected.map((s) => s.file).filter(Boolean));
      localStagedFiles.value = localStagedFiles.value.filter((f) => !filesToDrop.has(f));
      localSelectedIds.value = new Set();
      rebuildStagedLocalRows();
      deleteConfirmOpen.value = false;
      addLog("info", `${selected.length} arquivo(s) removido(s) da lista local.`);
      return;
    }
    if (!localDirHandle.value) return;
    let failed = 0;
    for (const row of selected) {
      try {
        await localDirHandle.value.removeEntry(row.name, { recursive: row.type === "folder" });
        addLog("success", `Excluído localmente: ${row.name}`);
      } catch (err) {
        failed += 1;
        addLog("error", `Falha ao excluir '${row.name}' localmente: ${String(err)}`);
      }
    }
    deleteConfirmOpen.value = false;
    if (failed > 0) notifyWarning(`${failed} item(ns) não puderam ser excluídos.`);
    await refreshLocal();
    return;
  }

  const selected = remoteRows.value.filter((r) => remoteSelectedIds.value.has(r.id));
  if (selected.length === 0) {
    deleteConfirmOpen.value = false;
    return;
  }
  remoteBusy.value = true;
  try {
    const res = await deleteAgentFiles(
      props.agentId,
      selected.map((s) => s.path),
      props.platform || "windows",
    );
    const results = Array.isArray(res?.results) ? res.results : [];
    const failed = results.filter((r: { success?: boolean }) => !r.success);
    if (failed.length > 0) {
      notifyWarning(`${failed.length} de ${selected.length} item(ns) não puderam ser excluídos.`);
      addLog("warning", `Exclusão parcial no remoto: ${failed.length} falha(s).`);
    } else {
      notifySuccess(`${selected.length} item(ns) excluído(s) no computador remoto.`);
      addLog("success", `Excluído(s) no remoto: ${selected.map((s) => s.name).join(", ")}`);
    }
    deleteConfirmOpen.value = false;
    await loadRemoteDir(remoteCurrentPath.value, { preserveHistory: true });
  } catch (err) {
    const msg = getFileBrowserErrorMessage(err, "Erro ao excluir item(ns) no remoto.");
    notifyError(msg);
    addLog("error", `Erro na exclusão remota: ${msg}`);
  } finally {
    remoteBusy.value = false;
  }
}

// Recursive local folder collection for Enviar ->
async function collectLocalEntriesRecursive(
  row: LocalRowItem,
  baseRemoteDir: string,
): Promise<{ dirsToCreate: Array<{ parent: string; name: string }>; files: Array<{ file: File; destDir: string }> }> {
  const dirsToCreate: Array<{ parent: string; name: string }> = [];
  const files: Array<{ file: File; destDir: string }> = [];

  if (row.type === "file") {
    const f = row.file || (row.handle && row.handle.kind === "file" ? await row.handle.getFile() : null);
    if (f) files.push({ file: f, destDir: baseRemoteDir });
    return { dirsToCreate, files };
  }

  if (row.handle && row.handle.kind === "directory") {
    const walk = async (dirHandle: LocalDirHandle, parentRemote: string, folderName: string) => {
      dirsToCreate.push({ parent: parentRemote, name: folderName });
      const nextRemote = joinRemotePath(parentRemote, folderName);
      for await (const entry of dirHandle.values()) {
        if (entry.kind === "directory") {
          await walk(entry, nextRemote, entry.name);
        } else {
          const f = await entry.getFile();
          files.push({ file: f, destDir: nextRemote });
        }
      }
    };
    await walk(row.handle, baseRemoteDir, row.name);
  }
  return { dirsToCreate, files };
}

async function handleSendToRemote() {
  if (!canSendToRemote.value) return;
  const selected = localRows.value.filter((r) => localSelectedIds.value.has(r.id));
  if (selected.length === 0) return;

  const targetRemote = resolveKnownWindowsJunction(remoteCurrentPath.value) || remoteCurrentPath.value;
  if (targetRemote !== remoteCurrentPath.value) {
    addLog("info", `Envio redirecionado do atalho '${remoteCurrentPath.value}' para '${targetRemote}'.`);
  }
  const allDirs: Array<{ parent: string; name: string }> = [];
  const allFiles: Array<{ file: File; destDir: string }> = [];

  for (const row of selected) {
    try {
      const collected = await collectLocalEntriesRecursive(row, targetRemote);
      allDirs.push(...collected.dirsToCreate);
      allFiles.push(...collected.files);
    } catch (err) {
      addLog("error", `Não foi possível ler '${row.name}' localmente: ${String(err)}`);
    }
  }

  // Create remote folders first for folder uploads
  for (const d of allDirs) {
    try {
      await createAgentFileFolder(props.agentId, d.parent, d.name, props.platform || "windows");
      addLog("info", `Pasta remota criada: ${joinRemotePath(d.parent, d.name)}`);
    } catch (err) {
      if (!isDuplicateNameError(err)) {
        addLog("error", `Falha ao criar pasta '${d.name}': ${getFileBrowserErrorMessage(err)}`);
      }
    }
  }

  if (allFiles.length === 0) {
    if (allDirs.length > 0) {
      await loadRemoteDir(remoteCurrentPath.value, { preserveHistory: true });
      notifySuccess("Pasta(s) criada(s) no computador remoto.");
    }
    return;
  }

  await enqueueUploadsForFolder(allFiles, true);
}

async function enqueueUploadsForFolder(
  entries: Array<{ file: File; destDir: string }>,
  checkConflictsForRoot: boolean,
) {
  let conflictPolicy: "replace" | "skip" = "replace";
  let filteredEntries = entries;

  if (checkConflictsForRoot && entries.length > 0) {
    const rootDest = remoteCurrentPath.value;
    const rootNames = Array.from(
      new Set(entries.filter((e) => e.destDir === rootDest).map((e) => e.file.name)),
    );
    if (rootNames.length > 0) {
      try {
        const res = await checkAgentExistingNames(props.agentId, rootDest, rootNames.slice(0, 100));
        const existing = Array.isArray(res?.existing) ? res.existing : [];
        if (existing.length > 0) {
          const decision = await askConflict(
            `Já existe(m) ${existing.length} arquivo(s) com o mesmo nome em ${rootDest}. O que deseja fazer?`,
            existing,
          );
          if (decision === "cancel") {
            addLog("info", "Envio cancelado pelo usuário (conflito de nomes).");
            return;
          }
          conflictPolicy = decision;
          if (decision === "skip") {
            const skipSet = new Set(
              existing.map((n: string) => (isWindows.value ? n.toLowerCase() : n)),
            );
            filteredEntries = entries.filter((e) => {
              if (e.destDir !== rootDest) return true;
              const key = isWindows.value ? e.file.name.toLowerCase() : e.file.name;
              return !skipSet.has(key);
            });
            const skippedCount = entries.length - filteredEntries.length;
            if (skippedCount > 0) {
              addLog("warning", `${skippedCount} arquivo(s) existente(s) pulado(s) no envio.`);
            }
            if (filteredEntries.length === 0) {
              return;
            }
          }
        }
      } catch {
        // Proceed with replace if exists check fails transiently
      }
    }
  }

  let queued = 0;
  for (const e of filteredEntries) {
    jobs.value.unshift({
      id: `job-${++jobSeq}`,
      direction: "upload",
      kind: "file",
      name: e.file.name,
      destinationLabel: `→ ${e.destDir}`,
      status: "queued",
      transferredBytes: 0,
      totalBytes: e.file.size,
      speedLabel: "",
      error: "",
      file: e.file,
      remoteDestDir: e.destDir,
      conflictPolicy,
    });
    queued += 1;
  }
  bottomTab.value = "queue";
  addLog("info", `${queued} arquivo(s) adicionado(s) à fila de envio para ${remoteCurrentPath.value}.`);
  void processUploadQueue();
}

async function processUploadQueue() {
  if (uploadRunnerActive) return;
  uploadRunnerActive = true;
  let needsRemoteRefresh = false;

  try {
    while (true) {
      const next = [...jobs.value].reverse().find((j) => j.direction === "upload" && j.status === "queued");
      if (!next || !next.file || !next.remoteDestDir) break;

      const controller = new AbortController();
      const intent: TransferAbortIntent = { mode: "cancel" };
      abortControllers.set(next.id, controller);
      abortIntents.set(next.id, intent);

      next.status = "initializing";
      next.startedAtMs = Date.now();
      next.error = "";
      addLog("info", `Enviando '${next.name}' para ${next.remoteDestDir}...`);

      try {
        await runFileUploadTransfer(props.agentId, next.file, next.remoteDestDir, {
          signal: controller.signal,
          abortIntent: intent,
          chunkSize: FILE_TRANSFER_DEFAULT_CHUNK_SIZE,
          conflictPolicy: next.conflictPolicy ?? "replace",
          onSession: (sid) => {
            next.sessionId = sid;
          },
          onProgress: (p) => {
            next.status = "running";
            next.transferredBytes = p.committedOffset || p.acceptedOffset || 0;
            next.totalBytes = p.totalSize || next.totalBytes;
            next.speedLabel = formatSpeed(next.transferredBytes, next.startedAtMs);
          },
        });
        next.status = "completed";
        next.transferredBytes = next.totalBytes;
        next.speedLabel = "";
        needsRemoteRefresh = true;
        addLog("success", `Enviado com sucesso: '${next.name}' (${formatSize(next.totalBytes)})`);
      } catch (err) {
        if (isUploadAbortError(err) || controller.signal.aborted) {
          next.status = "cancelled";
          addLog("warning", `Envio cancelado: '${next.name}'`);
        } else {
          next.status = "failed";
          next.error = formatFriendlyTransferError(getFileBrowserErrorMessage(err, "Falha no envio do arquivo."));
          addLog("error", `Erro ao enviar '${next.name}': ${next.error}`);
          notifyError(`Erro ao enviar ${next.name}: ${next.error}`);
        }
      } finally {
        abortControllers.delete(next.id);
        abortIntents.delete(next.id);
      }
    }
  } finally {
    uploadRunnerActive = false;
    if (needsRemoteRefresh && remoteMode.value === "new" && remoteCurrentPath.value) {
      await loadRemoteDir(remoteCurrentPath.value, { preserveHistory: true });
    }
  }
}

// Receive <- from remote
async function handleReceiveFromRemote() {
  if (!canReceiveFromRemote.value) return;
  const selected = remoteRows.value.filter((r) => remoteSelectedIds.value.has(r.id));
  if (selected.length === 0) return;

  const hasFolders = selected.some((s) => s.type === "folder");
  let destDirHandle = localDirHandle.value;

  if (!destDirHandle && (hasFolders || selected.length > 1)) {
    const label = hasFolders
      ? `${selected.length} item(ns) (incluindo pasta)`
      : `${selected.length} arquivos`;
    const choice = await askReceiveChoice(label);
    if (choice === "cancel") return;
    if (choice === "folder") {
      const picked = await pickLocalDirectory();
      if (!picked) return;
      destDirHandle = picked;
    } else {
      enqueueArchiveDownload(selected, null);
      return;
    }
  }

  // Check local conflicts if writing directly into an open local folder
  if (destDirHandle && !hasFolders) {
    const collisions: string[] = [];
    for (const item of selected) {
      try {
        await destDirHandle.getFileHandle(item.name, { create: false });
        collisions.push(item.name);
      } catch {
        // does not exist
      }
    }
    if (collisions.length > 0) {
      const decision = await askConflict(
        `Já existe(m) ${collisions.length} arquivo(s) com o mesmo nome em ${localDisplayPath.value}. O que deseja fazer?`,
        collisions,
      );
      if (decision === "cancel") return;
      if (decision === "skip") {
        const skipSet = new Set(collisions.map((c) => c.toLowerCase()));
        const remaining = selected.filter((s) => !skipSet.has(s.name.toLowerCase()));
        if (remaining.length === 0) {
          addLog("info", "Todos os arquivos já existiam localmente e foram pulados.");
          return;
        }
        for (const item of remaining) {
          enqueueSingleDownload(item, destDirHandle);
        }
        bottomTab.value = "queue";
        void processDownloadQueue();
        return;
      }
    }
  }

  if (hasFolders) {
    enqueueArchiveDownload(selected, destDirHandle);
  } else {
    for (const item of selected) {
      enqueueSingleDownload(item, destDirHandle);
    }
    bottomTab.value = "queue";
    void processDownloadQueue();
  }
}

function enqueueSingleDownload(item: FileBrowserItem, destDirHandle: LocalDirHandle | null) {
  jobs.value.unshift({
    id: `job-${++jobSeq}`,
    direction: "download",
    kind: "file",
    name: item.name,
    destinationLabel: destDirHandle ? `← ${localDisplayPath.value}` : "← Downloads do navegador",
    status: "queued",
    transferredBytes: 0,
    totalBytes: item.sizeBytes || 0,
    speedLabel: "",
    error: "",
    remoteSourcePath: item.path,
    localDestDirHandle: destDirHandle,
  });
}

function enqueueArchiveDownload(items: FileBrowserItem[], destDirHandle: LocalDirHandle | null) {
  const zipName = deriveArchiveDownloadName(items);
  jobs.value.unshift({
    id: `job-${++jobSeq}`,
    direction: "download",
    kind: "archive",
    name: zipName,
    destinationLabel: destDirHandle ? `← ${localDisplayPath.value}` : "← Downloads do navegador",
    status: "queued",
    transferredBytes: 0,
    totalBytes: 0,
    speedLabel: "",
    error: "",
    archivePaths: items.map((i) => i.path),
    localDestDirHandle: destDirHandle,
  });
  bottomTab.value = "queue";
  addLog("info", `Arquivo compactado '${zipName}' adicionado à fila de recebimento.`);
  void processDownloadQueue();
}

async function processDownloadQueue() {
  if (downloadRunnerActive) return;
  downloadRunnerActive = true;
  let needsLocalRefresh = false;

  try {
    while (true) {
      const next = [...jobs.value].reverse().find((j) => j.direction === "download" && j.status === "queued");
      if (!next) break;

      const controller = new AbortController();
      const intent: TransferAbortIntent = { mode: "cancel" };
      abortControllers.set(next.id, controller);
      abortIntents.set(next.id, intent);

      next.status = "initializing";
      next.startedAtMs = Date.now();
      next.error = "";
      addLog("info", `Recebendo '${next.name}'...`);

      try {
        let targetHandle: FileSystemFileHandle | undefined;
        if (next.localDestDirHandle) {
          targetHandle = (await next.localDestDirHandle.getFileHandle(next.name, {
            create: true,
          })) as unknown as FileSystemFileHandle;
        }

        const commonOpts = {
          signal: controller.signal,
          abortIntent: intent,
          fileHandle: targetHandle,
          onSession: (sid: string) => {
            next.sessionId = sid;
          },
          onStatus: (st: "initializing" | "downloading" | "completing") => {
            if (st === "downloading") next.status = "running";
            else next.status = st;
          },
          onProgress: (p: { committedOffset: number; totalSize: number }) => {
            next.status = "running";
            next.transferredBytes = p.committedOffset || 0;
            next.totalBytes = p.totalSize || next.totalBytes;
            next.speedLabel = formatSpeed(next.transferredBytes, next.startedAtMs);
          },
        };

        if (next.kind === "archive" && next.archivePaths?.length) {
          const prepared = prepareArchivePaths(next.archivePaths);
          for (const rep of prepared.replaced) {
            addLog("info", `Atalho do Windows '${rep.from}' resolvido para pasta real '${rep.to}'.`);
          }
          let activePaths = prepared.paths;
          let archiveDone = false;
          const maxRetries = activePaths.length + 3;
          let skippedPaths: string[] = [];

          for (let attempt = 0; attempt < maxRetries && !archiveDone; attempt++) {
            if (activePaths.length === 0) {
              break;
            }
            try {
              const res = await runArchiveDownloadTransfer(
                props.agentId,
                activePaths,
                next.name,
                commonOpts,
              );
              next.totalBytes = res.bytesWritten || next.totalBytes;
              next.transferredBytes = next.totalBytes;
              if (Array.isArray(res.warnings) && res.warnings.length > 0) {
                addLog(
                  "warning",
                  `${res.warnings.length} aviso(s) durante '${next.name}': ${res.warnings.slice(0, 5).join(" | ")}${res.warnings.length > 5 ? " ..." : ""}`,
                );
              }
              archiveDone = true;
            } catch (archErr) {
              if (isDownloadAbortError(archErr) || controller.signal.aborted) {
                throw archErr;
              }
              const rawMsg = getFileBrowserErrorMessage(archErr, "");
              const badSymlink = extractSymlinkPathFromError(rawMsg);
              if (badSymlink) {
                const resolvedTarget = resolveKnownWindowsJunction(badSymlink);
                const badKey = isWindows.value
                  ? badSymlink.replace(/\\+$/, "").toLowerCase()
                  : badSymlink;
                const filtered = activePaths.filter((p) => {
                  const pKey = isWindows.value ? p.replace(/\\+$/, "").toLowerCase() : p;
                  return pKey !== badKey;
                });
                if (resolvedTarget) {
                  const targetKey = resolvedTarget.replace(/\\+$/, "").toLowerCase();
                  const alreadyIn = filtered.some(
                    (p) => p.replace(/\\+$/, "").toLowerCase() === targetKey,
                  );
                  if (!alreadyIn) filtered.push(resolvedTarget);
                  addLog(
                    "info",
                    `Link simbólico '${badSymlink}' substituído pela pasta real '${resolvedTarget}'. Retentando...`,
                  );
                } else {
                  skippedPaths.push(badSymlink);
                  addLog(
                    "warning",
                    `Link simbólico/atalho ignorado na compactação: '${badSymlink}'. Continuando com os demais arquivos...`,
                  );
                }
                if (filtered.length !== activePaths.length || resolvedTarget) {
                  activePaths = filtered;
                  continue;
                }
              }
              throw archErr;
            }
          }

          if (!archiveDone) {
            if (skippedPaths.length > 0) {
              // Fallback: browse inside unknown symlink folder and queue real files inside it
              let queuedFallback = 0;
              for (const sp of skippedPaths) {
                try {
                  const listing = await fetchAgentFiles(
                    props.agentId,
                    sp,
                    1,
                    FILE_BROWSER_DEFAULT_PAGE_SIZE,
                    props.platform || "windows",
                    "",
                  );
                  const items = mapApiItemsToFileBrowserItems(
                    listing?.items ?? [],
                    props.platform || "windows",
                  );
                  for (const subItem of items) {
                    if (subItem.type === "file") {
                      enqueueSingleDownload(subItem, next.localDestDirHandle ?? null);
                      queuedFallback += 1;
                    }
                  }
                } catch {
                  // skip unreadable symlink target
                }
              }
              if (queuedFallback > 0) {
                next.status = "cancelled";
                addLog(
                  "warning",
                  `Pasta de atalho detectada: ${queuedFallback} arquivo(s) real(is) enfileirado(s) individualmente.`,
                );
                continue;
              }
            }
            throw new Error(
              "Os itens selecionados são apenas atalhos/links simbólicos do Windows. Abra a pasta real de destino (ex.: C:\\Users\\Default ou C:\\ProgramData).",
            );
          }
        } else if (next.remoteSourcePath) {
          const res = await runFileDownloadTransfer(props.agentId, next.remoteSourcePath, commonOpts);
          next.totalBytes = res.bytesWritten || next.totalBytes;
          next.transferredBytes = next.totalBytes;
        }

        next.status = "completed";
        next.speedLabel = "";
        if (next.localDestDirHandle) needsLocalRefresh = true;
        addLog("success", `Recebido com sucesso: '${next.name}' (${formatSize(next.totalBytes)})`);
      } catch (err) {
        if (isDownloadAbortError(err) || controller.signal.aborted) {
          next.status = "cancelled";
          addLog("warning", `Recebimento cancelado: '${next.name}'`);
        } else {
          next.status = "failed";
          next.error = formatFriendlyTransferError(getFileBrowserErrorMessage(err, "Falha ao baixar arquivo."));
          addLog("error", `Erro ao receber '${next.name}': ${next.error}`);
          notifyError(`Erro ao receber ${next.name}: ${next.error}`);
        }
      } finally {
        abortControllers.delete(next.id);
        abortIntents.delete(next.id);
      }
    }
  } finally {
    downloadRunnerActive = false;
    if (needsLocalRefresh && localDirHandle.value) {
      await refreshLocal();
    }
  }
}

// Job actions
async function cancelJob(job: TransferJob) {
  if (job.status === "queued") {
    job.status = "cancelled";
    addLog("warning", `Cancelado na fila: '${job.name}'`);
    return;
  }
  const intent = abortIntents.get(job.id);
  if (intent) intent.mode = "cancel";
  abortControllers.get(job.id)?.abort();
  if (job.sessionId) {
    try {
      if (job.direction === "upload") {
        await cancelAgentFileUpload(props.agentId, job.sessionId, "user");
      } else {
        await cancelAgentFileDownload(props.agentId, job.sessionId, "user");
      }
    } catch {
      // session already closed or finished
    }
  }
}

function removeJob(id: string) {
  jobs.value = jobs.value.filter((j) => j.id !== id);
}

function clearFinishedJobs() {
  jobs.value = jobs.value.filter((j) => !isJobTerminal(j.status));
}

// Auto-initialize remote directory on first open
watch(
  () => props.modelValue,
  (open) => {
    if (open && remoteMode.value === "unknown") {
      void initRemoteBrowser();
    }
  },
  { immediate: true },
);

onBeforeUnmount(() => {
  stopDrag();
  for (const [, intent] of abortIntents) {
    intent.mode = "cancel";
  }
  for (const [, ctrl] of abortControllers) {
    ctrl.abort();
  }
  abortControllers.clear();
  abortIntents.clear();
});
</script>

<style scoped>
.tvft-hidden-input {
  position: fixed;
  width: 1px;
  height: 1px;
  opacity: 0;
  pointer-events: none;
}

.tvft-minimized-pill {
  position: fixed;
  right: 18px;
  bottom: 36px;
  z-index: 4200;
  gap: 8px;
  padding: 6px 10px 6px 12px;
  border-radius: 24px;
  border: 1.5px solid #99DDC8;
  background: linear-gradient(180deg, #1E332F 0%, #283F3B 100%);
  user-select: none;
}

.tvft-svg-icon {
  width: 19px;
  height: 19px;
  color: #E2F1EC;
  flex-shrink: 0;
}

.tvft-overlay {
  position: fixed;
  inset: 0;
  z-index: 4200;
  background: rgba(9, 12, 11, 0.34);
  padding: 16px;
}

.tvft-window {
  width: min(1160px, 96vw);
  height: min(740px, 90vh);
  border-radius: 10px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  border: 1px solid #354C48;
}

.tvft-window--maximized {
  width: 99vw;
  height: calc(100vh - 38px);
  transform: none !important;
  border-radius: 6px;
}

.tvft-window--light {
  background: #f4f7f6;
  color: #1e293b;
}

.tvft-window--dark {
  background: #14221F;
  color: #e2e8f0;
}

.tvft-header {
  height: 40px;
  background: linear-gradient(180deg, #1E332F 0%, #283F3B 100%);
  cursor: move;
  user-select: none;
  flex-shrink: 0;
}

.tvft-header-icon {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  background: rgba(15, 29, 26, 0.72);
  border: 1px solid rgba(153, 221, 200, 0.35);
}

.tvft-accent-bar {
  height: 3px;
  background: linear-gradient(90deg, #0284c7 0%, #99DDC8 50%, #659B5E 100%);
  flex-shrink: 0;
}

.tvft-legacy-banner {
  background: rgba(245, 158, 11, 0.14);
  border-bottom: 1px solid rgba(245, 158, 11, 0.35);
}

.tvft-body {
  flex: 1 1 auto;
  overflow: hidden;
  padding: 8px 8px 4px;
  gap: 6px;
}

.tvft-pane {
  border-radius: 7px;
  overflow: hidden;
  border: 1px solid rgba(100, 116, 139, 0.28);
}

.tvft-window--light .tvft-pane {
  background: #ffffff;
}

.tvft-window--dark .tvft-pane {
  background: #182825;
  border-color: rgba(153, 221, 200, 0.18);
}

.tvft-pane--drop {
  outline: 2px dashed #0284c7;
  outline-offset: -2px;
}

.tvft-pane-title {
  border-bottom: 1px solid rgba(100, 116, 139, 0.2);
  gap: 8px;
  flex-shrink: 0;
}

.tvft-host-avatar {
  width: 34px;
  height: 34px;
  border-radius: 7px;
  flex-shrink: 0;
}

.tvft-host-avatar--local {
  background: linear-gradient(135deg, #475569 0%, #334155 100%);
}

.tvft-host-avatar--remote {
  background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
}

.tvft-btn-local-pick {
  background: #283F3B;
  color: #FFFFFF;
}

.tvft-nav,
.tvft-subbar {
  border-bottom: 1px solid rgba(100, 116, 139, 0.16);
  flex-shrink: 0;
}

.tvft-path-box {
  height: 28px;
  border-radius: 4px;
  border: 1px solid rgba(100, 116, 139, 0.35);
  overflow: hidden;
}

.tvft-path-input :deep(.q-field__control) {
  height: 28px;
  min-height: 28px;
  font-size: 12px;
}

.tvft-search-input {
  width: 150px;
}

.tvft-search-input :deep(.q-field__control) {
  height: 26px;
  min-height: 26px;
  font-size: 11.5px;
}

.tvft-muted {
  opacity: 0.7;
}

.tvft-table-wrap {
  overflow: auto;
  flex: 1 1 auto;
}

.tvft-drop-hint {
  position: absolute;
  inset: 0;
  z-index: 5;
  background: rgba(2, 132, 199, 0.14);
  backdrop-filter: blur(2px);
  pointer-events: none;
}

.tvft-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  font-size: 12px;
}

.tvft-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  text-align: left;
  font-weight: 600;
  padding: 5px 6px;
  font-size: 11px;
  user-select: none;
  border-bottom: 1px solid rgba(100, 116, 139, 0.25);
}

.tvft-window--light .tvft-table thead th {
  background: #f1f5f9;
  color: #334155;
}

.tvft-window--dark .tvft-table thead th {
  background: #1d312d;
  color: #cbd5e1;
}

.tvft-table tbody tr {
  cursor: default;
  user-select: none;
  border-bottom: 1px solid rgba(100, 116, 139, 0.1);
}

.tvft-window--light .tvft-table tbody tr:hover {
  background: #eef6fc;
}

.tvft-window--dark .tvft-table tbody tr:hover {
  background: rgba(153, 221, 200, 0.08);
}

.tvft-window--light .tvft-table tbody tr.tvft-row--selected {
  background: #cfe8fa;
}

.tvft-window--dark .tvft-table tbody tr.tvft-row--selected {
  background: rgba(2, 132, 199, 0.34);
}

.tvft-table td {
  padding: 4px 6px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tvft-col-check {
  width: 28px;
  text-align: center !important;
}

.tvft-col-name {
  width: 44%;
}

.tvft-col-size {
  width: 17%;
  text-align: right !important;
}

.tvft-col-type {
  width: 17%;
}

.tvft-col-mod {
  width: 22%;
}

.tvft-pane-footer {
  height: 24px;
  border-top: 1px solid rgba(100, 116, 139, 0.2);
  font-size: 11px;
  flex-shrink: 0;
}

.tvft-center-bar {
  width: 72px;
  flex-shrink: 0;
}

.tvft-transfer-btn {
  width: 66px;
  height: 54px;
  border-radius: 7px;
  color: #ffffff;
}

.tvft-transfer-btn--send {
  background: #659B5E;
}

.tvft-transfer-btn--receive {
  background: #0284c7;
}

.tvft-bottom {
  height: 155px;
  margin: 4px 8px 6px;
  border-radius: 7px;
  overflow: hidden;
  border: 1px solid rgba(100, 116, 139, 0.28);
  flex-shrink: 0;
}

.tvft-window--light .tvft-bottom {
  background: #ffffff;
}

.tvft-window--dark .tvft-bottom {
  background: #182825;
  border-color: rgba(153, 221, 200, 0.18);
}

.tvft-bottom-tabs {
  height: 28px;
  border-bottom: 1px solid rgba(100, 116, 139, 0.2);
  flex-shrink: 0;
}

.tvft-tab-btn {
  border: 0;
  background: transparent;
  color: inherit;
  padding: 4px 12px;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  border-bottom: 2px solid transparent;
  opacity: 0.72;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.tvft-tab-btn--active {
  opacity: 1;
  font-weight: 700;
  border-bottom-color: #0284c7;
}

.tvft-tab-badge {
  background: #0284c7;
  color: #fff;
  font-size: 10px;
  border-radius: 10px;
  padding: 0 5px;
  line-height: 15px;
}

.tvft-bottom-content {
  flex: 1 1 auto;
  overflow: auto;
}

.tvft-queue-table {
  width: 100%;
  border-collapse: collapse;
}

.tvft-queue-table td {
  padding: 5px 8px;
  border-bottom: 1px solid rgba(100, 116, 139, 0.12);
}

.tvft-log-list {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11px;
  line-height: 1.5;
}

.tvft-log-line {
  padding: 1px 0;
}

.tvft-log-time {
  opacity: 0.6;
  flex-shrink: 0;
}

.tvft-footer {
  height: 36px;
  border-top: 1px solid rgba(100, 116, 139, 0.22);
  flex-shrink: 0;
}

.tvft-link-btn {
  border: 0;
  background: transparent;
  color: #0284c7;
  font-size: 12px;
  cursor: pointer;
  padding: 0;
}

.tvft-link-btn:disabled {
  opacity: 0.4;
  cursor: default;
}

@media (max-width: 820px) {
  .tvft-body {
    flex-direction: column;
    overflow: auto;
  }
  .tvft-center-bar {
    flex-direction: row;
    width: 100%;
    padding: 4px 0;
  }
  .tvft-transfer-btn {
    width: 120px;
    height: 36px;
  }
}
</style>
