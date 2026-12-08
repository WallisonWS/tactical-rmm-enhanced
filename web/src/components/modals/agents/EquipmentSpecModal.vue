<template>
  <q-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <q-card
      v-if="currentItem"
      class="trmm-spec-card column no-wrap"
      :class="$q.dark.isActive ? 'trmm-spec-card--dark text-white' : 'trmm-spec-card--light text-dark'"
    >
      <!-- Corporate Header -->
      <div class="trmm-spec-hdr row items-center justify-between no-wrap q-px-md q-py-sm">
        <div class="row items-center no-wrap" style="gap: 10px; min-width: 0">
          <div class="trmm-spec-icon-box">
            <q-icon :name="categoryIcon" size="22px" style="color: #99DDC8" />
          </div>
          <div style="min-width: 0">
            <div class="row items-center wrap" style="gap: 6px">
              <span class="text-subtitle1 text-weight-bold text-white ellipsis" style="max-width: 420px">
                {{ displayName }}
              </span>
              <q-badge
                v-if="displayPatrimonio"
                style="background: #659B5E; color: #fff; font-weight: 700; border-radius: 5px"
              >
                Pat: {{ displayPatrimonio }}
              </q-badge>
              <q-badge
                v-if="activeLifecycle.state === 'emprestado'"
                color="purple-6"
                text-color="white"
                class="text-weight-bold"
              >
                EMPRESTADO
              </q-badge>
              <q-badge
                v-else-if="activeLifecycle.state === 'manutencao'"
                color="deep-orange-7"
                text-color="white"
                class="text-weight-bold"
              >
                EM MANUTENÇÃO
              </q-badge>
              <q-badge
                v-if="activeLifecycle.is_overdue"
                color="negative"
                text-color="white"
                class="text-weight-bold"
              >
                ATRASADO (+{{ activeLifecycle.days_overdue }}d)
              </q-badge>
            </div>
            <div class="text-caption" style="color: rgba(226, 232, 240, 0.85)">
              {{ currentItem.client_name || "—" }} / {{ currentItem.site_name || "—" }}
              &bull; {{ currentItem.category_label || currentItem.category }}
              <span v-if="displaySector && displaySector !== '—'"> &bull; Setor: {{ displaySector }}</span>
            </div>
          </div>
        </div>

        <div class="row items-center no-wrap" style="gap: 6px">
          <q-btn
            dense
            unelevated
            no-caps
            icon="print"
            :label="
              activeLifecycle.state === 'emprestado'
                ? 'Termo de Empréstimo'
                : activeLifecycle.state === 'manutencao'
                  ? 'Ficha Manutenção'
                  : 'Imprimir Ficha'
            "
            style="background: rgba(153, 221, 200, 0.18); color: #99DDC8; border: 1px solid rgba(153, 221, 200, 0.4); border-radius: 7px"
            class="q-px-sm"
            @click="printSpecSheet"
          />
          <q-btn dense flat round icon="close" color="white" @click="$emit('update:modelValue', false)" />
        </div>
      </div>
      <div style="height: 3px; flex: 0 0 auto; background: linear-gradient(90deg, #99DDC8 0%, #95BF74 50%, #659B5E 100%)" />

      <!-- Body -->
      <q-card-section class="col scroll q-pa-md q-gutter-y-md">
        <!-- Lifecycle Control Banner & Quick Actions -->
        <div
          class="trmm-lc-panel q-pa-sm"
          :class="[
            activeLifecycle.state === 'emprestado'
              ? 'trmm-lc-panel--loan'
              : activeLifecycle.state === 'manutencao'
                ? 'trmm-lc-panel--maint'
                : $q.dark.isActive
                  ? 'trmm-lc-panel--normal-dark'
                  : 'trmm-lc-panel--normal-light',
          ]"
        >
          <div class="row items-center justify-between wrap" style="gap: 8px">
            <div class="row items-center no-wrap" style="gap: 10px">
              <q-icon
                :name="
                  activeLifecycle.state === 'emprestado'
                    ? 'handshake'
                    : activeLifecycle.state === 'manutencao'
                      ? 'build_circle'
                      : 'verified_user'
                "
                size="28px"
                :color="
                  activeLifecycle.state === 'emprestado'
                    ? 'purple-4'
                    : activeLifecycle.state === 'manutencao'
                      ? 'deep-orange-4'
                      : 'positive'
                "
              />
              <div>
                <div class="text-subtitle2 text-weight-bold">
                  <template v-if="activeLifecycle.state === 'emprestado'">
                    Equipamento Emprestado para: {{ activeLifecycle.borrower || "Pessoa não informada" }}
                  </template>
                  <template v-else-if="activeLifecycle.state === 'manutencao'">
                    Equipamento em Manutenção{{ activeLifecycle.vendor ? ` — ${activeLifecycle.vendor}` : "" }}
                  </template>
                  <template v-else>
                    Situação Operacional: Em Operação Normal
                  </template>
                </div>
                <div class="text-caption" :class="$q.dark.isActive ? 'text-grey-4' : 'text-grey-8'">
                  <template v-if="activeLifecycle.state === 'emprestado'">
                    <span v-if="activeLifecycle.borrower_contact">Contato / Setor: <b>{{ activeLifecycle.borrower_contact }}</b> &bull; </span>
                    <span v-if="activeLifecycle.started_at_br">Emprestado em: <b>{{ activeLifecycle.started_at_br }}</b></span>
                    <span v-if="activeLifecycle.days_elapsed !== null"> ({{ activeLifecycle.days_elapsed }} dia(s))</span>
                    <span v-if="activeLifecycle.expected_return_br"> &bull; Previsão de devolução: <b>{{ activeLifecycle.expected_return_br }}</b></span>
                    <div v-if="activeLifecycle.reason" class="q-mt-xs">Motivo / Local de uso: {{ activeLifecycle.reason }}</div>
                  </template>
                  <template v-else-if="activeLifecycle.state === 'manutencao'">
                    <span v-if="activeLifecycle.ticket">OS / Chamado: <b>{{ activeLifecycle.ticket }}</b> &bull; </span>
                    <span v-if="activeLifecycle.started_at_br">Enviado em: <b>{{ activeLifecycle.started_at_br }}</b></span>
                    <span v-if="activeLifecycle.days_elapsed !== null"> ({{ activeLifecycle.days_elapsed }} dia(s))</span>
                    <span v-if="activeLifecycle.expected_return_br"> &bull; Previsão de retorno: <b>{{ activeLifecycle.expected_return_br }}</b></span>
                    <div v-if="activeLifecycle.reason" class="q-mt-xs">Defeito / Motivo: {{ activeLifecycle.reason }}</div>
                  </template>
                  <template v-else>
                    Use os botões ao lado para registrar envio à <b>Manutenção</b> ou <b>Empréstimo para uma Pessoa</b> com histórico completo e termo imprimível.
                  </template>
                </div>
              </div>
            </div>

            <div class="row items-center wrap" style="gap: 6px">
              <q-btn
                v-if="activeLifecycle.state !== 'em_operacao'"
                dense
                unelevated
                no-caps
                color="positive"
                icon="assignment_return"
                :label="activeLifecycle.state === 'emprestado' ? 'Registrar Devolução' : 'Finalizar Manutenção'"
                class="q-px-sm"
                @click="openActionForm('return')"
              />
              <q-btn
                dense
                :unelevated="activeLifecycle.state !== 'manutencao'"
                :outline="activeLifecycle.state === 'manutencao'"
                no-caps
                color="deep-orange-7"
                icon="build"
                :label="activeLifecycle.state === 'manutencao' ? 'Editar Manutenção' : 'Enviar p/ Manutenção'"
                class="q-px-sm"
                @click="openActionForm('maintenance')"
              />
              <q-btn
                dense
                :unelevated="activeLifecycle.state !== 'emprestado'"
                :outline="activeLifecycle.state === 'emprestado'"
                no-caps
                color="purple-7"
                icon="handshake"
                :label="activeLifecycle.state === 'emprestado' ? 'Editar Empréstimo' : 'Emprestar p/ Pessoa'"
                class="q-px-sm"
                @click="openActionForm('loan')"
              />
            </div>
          </div>

          <!-- Inline Action Form: Maintenance / Loan / Return -->
          <div
            v-if="actionMode"
            class="q-mt-sm q-pa-sm"
            :class="$q.dark.isActive ? 'bg-grey-10' : 'bg-white'"
            style="border-radius: 8px; border: 1px solid rgba(148, 163, 184, 0.25)"
          >
            <div class="row items-center justify-between q-mb-xs">
              <div class="text-caption text-weight-bold text-uppercase">
                <span v-if="actionMode === 'maintenance'" class="text-deep-orange-5">Registrar / Atualizar Manutenção</span>
                <span v-else-if="actionMode === 'loan'" class="text-purple-4">Registrar / Atualizar Empréstimo de Equipamento</span>
                <span v-else class="text-positive">Confirmar Retorno / Devolução à Operação Normal</span>
              </div>
              <q-btn dense flat round size="xs" icon="close" @click="actionMode = null" />
            </div>

            <!-- Maintenance Inputs -->
            <div v-if="actionMode === 'maintenance'" class="row q-col-gutter-xs">
              <div class="col-12 col-sm-6">
                <q-input
                  v-model="lcForm.vendor"
                  dense
                  outlined
                  label="Assistência Técnica / Técnico Responsável"
                  placeholder="Ex: InfoTech Ceres / Garantia Dell"
                />
              </div>
              <div class="col-12 col-sm-6">
                <q-input
                  v-model="lcForm.ticket"
                  dense
                  outlined
                  label="Nº da OS / Chamado / Orçamento"
                  placeholder="Ex: OS-2026-0412"
                />
              </div>
              <div class="col-12 col-sm-4">
                <q-input
                  v-model="lcForm.started_at"
                  type="date"
                  dense
                  outlined
                  label="Data de Envio"
                />
              </div>
              <div class="col-12 col-sm-4">
                <q-input
                  v-model="lcForm.expected_return"
                  type="date"
                  dense
                  outlined
                  label="Previsão de Retorno"
                />
              </div>
              <div class="col-12 col-sm-4">
                <q-input
                  v-model="lcForm.reason"
                  dense
                  outlined
                  label="Defeito / Motivo"
                  placeholder="Ex: Fonte queimada / Tela trincada"
                />
              </div>
            </div>

            <!-- Loan Inputs -->
            <div v-else-if="actionMode === 'loan'" class="row q-col-gutter-xs">
              <div class="col-12 col-sm-6">
                <q-input
                  v-model="lcForm.borrower"
                  dense
                  outlined
                  autofocus
                  label="Pessoa para quem foi emprestado *"
                  placeholder="Ex: Dra. Mariana Silva / João Pedro"
                >
                  <template v-slot:prepend>
                    <q-icon name="person" color="purple-4" />
                  </template>
                </q-input>
              </div>
              <div class="col-12 col-sm-6">
                <q-input
                  v-model="lcForm.borrower_contact"
                  dense
                  outlined
                  label="Setor / Telefone / Documento"
                  placeholder="Ex: Enfermagem • (62) 99999-0000"
                />
              </div>
              <div class="col-12 col-sm-4">
                <q-input
                  v-model="lcForm.started_at"
                  type="date"
                  dense
                  outlined
                  label="Data do Empréstimo"
                />
              </div>
              <div class="col-12 col-sm-4">
                <q-input
                  v-model="lcForm.expected_return"
                  type="date"
                  dense
                  outlined
                  label="Previsão de Devolução"
                />
              </div>
              <div class="col-12 col-sm-4">
                <q-input
                  v-model="lcForm.reason"
                  dense
                  outlined
                  label="Motivo / Local de Uso"
                  placeholder="Ex: Plantão externo / Evento / Home office"
                />
              </div>
            </div>

            <!-- Return Input -->
            <div v-else class="row q-col-gutter-xs">
              <div class="col-12">
                <q-input
                  v-model="lcForm.note"
                  dense
                  outlined
                  autofocus
                  label="Observação da Devolução / Retorno (opcional)"
                  placeholder="Ex: Equipamento devolvido em perfeito estado / Conserto concluído com troca de SSD"
                />
              </div>
            </div>

            <div class="row justify-end q-gutter-xs q-mt-sm">
              <q-btn dense flat no-caps label="Cancelar" @click="actionMode = null" />
              <q-btn
                dense
                unelevated
                no-caps
                :color="actionMode === 'maintenance' ? 'deep-orange-7' : actionMode === 'loan' ? 'purple-7' : 'positive'"
                :icon="actionMode === 'maintenance' ? 'build' : actionMode === 'loan' ? 'handshake' : 'check_circle'"
                :label="
                  actionMode === 'maintenance'
                    ? 'Confirmar Manutenção'
                    : actionMode === 'loan'
                      ? 'Confirmar Empréstimo'
                      : 'Confirmar Retorno à Operação'
                "
                :loading="savingLifecycle"
                @click="submitLifecycleAction"
              />
            </div>
          </div>
        </div>

        <!-- Hardware & Identity Two-Column Grid -->
        <div class="row q-col-gutter-md">
          <!-- Column 1: Hardware Specifications -->
          <div class="col-12 col-md-7 q-gutter-y-sm">
            <q-card
              flat
              bordered
              :class="$q.dark.isActive ? 'bg-grey-10' : 'bg-white'"
              style="border-radius: 10px"
            >
              <q-card-section class="q-py-xs q-px-md row items-center justify-between" style="border-bottom: 1px solid rgba(148,163,184,0.16)">
                <div class="row items-center" style="gap: 6px">
                  <q-icon name="memory" color="teal-4" size="18px" />
                  <span class="text-subtitle2 text-weight-bold">Especificações Técnicas &amp; Hardware</span>
                </div>
                <q-spinner-dots v-if="loadingAgentDetail" color="teal-4" size="20px" />
                <q-badge v-else-if="displayHasAgent" :color="agentStatusColor" text-color="white">
                  {{ agentStatusLabel }}
                </q-badge>
                <q-badge v-else color="blue-grey-7" text-color="white">
                  Sem Agente / Inventário
                </q-badge>
              </q-card-section>

              <q-card-section class="q-pa-sm">
                <div class="row q-col-gutter-xs">
                  <div class="col-12 col-sm-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Fabricante / Modelo</span>
                      <span class="trmm-spec-val">{{ displayMakeModel }}</span>
                    </div>
                  </div>
                  <div class="col-12 col-sm-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Número de Série / Service Tag</span>
                      <span class="trmm-spec-val">{{ displaySerial }}</span>
                    </div>
                  </div>
                  <div v-if="cpuDisplay" class="col-12">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Processador (CPU)</span>
                      <span class="trmm-spec-val">{{ cpuDisplay }}</span>
                    </div>
                  </div>
                  <div v-if="ramDisplay" class="col-6 col-sm-4">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Memória RAM</span>
                      <span class="trmm-spec-val text-teal-4">{{ ramDisplay }}</span>
                    </div>
                  </div>
                  <div v-if="graphicsDisplay" class="col-6 col-sm-8">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Placa de Vídeo (GPU)</span>
                      <span class="trmm-spec-val">{{ graphicsDisplay }}</span>
                    </div>
                  </div>
                  <div class="col-12 col-sm-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Sistema Operacional / Função</span>
                      <span class="trmm-spec-val">{{ displayOs }}</span>
                    </div>
                  </div>
                  <div class="col-12 col-sm-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Tipo / Subtipo</span>
                      <span class="trmm-spec-val">{{ currentItem.asset_subtype || currentItem.category_label || "—" }}</span>
                    </div>
                  </div>
                  <div v-if="biosDisplay" class="col-12 col-sm-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">BIOS / Placa-Mãe</span>
                      <span class="trmm-spec-val">{{ biosDisplay }}</span>
                    </div>
                  </div>
                  <div v-if="uptimeDisplay" class="col-12 col-sm-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Tempo Ligado / Último Boot</span>
                      <span class="trmm-spec-val">{{ uptimeDisplay }}</span>
                    </div>
                  </div>
                </div>

                <!-- Partitions / Disks Progress Bars -->
                <div v-if="diskPartitions.length > 0" class="q-mt-sm">
                  <div class="trmm-spec-lbl q-mb-xs">Armazenamento (Partições)</div>
                  <div class="q-gutter-y-xs">
                    <div
                      v-for="(d, idx) in diskPartitions"
                      :key="idx"
                      class="q-pa-xs"
                      style="border-radius: 6px; background: rgba(148, 163, 184, 0.08)"
                    >
                      <div class="row items-center justify-between text-caption q-mb-xs">
                        <span class="text-weight-bold">{{ d.device }} ({{ d.fstype || "NTFS" }})</span>
                        <span>{{ d.used }} usados de {{ d.total }} ({{ d.free }} livres &bull; {{ d.percent }}%)</span>
                      </div>
                      <q-linear-progress
                        rounded
                        size="7px"
                        :value="Math.min(1, Math.max(0, Number(d.percent || 0) / 100))"
                        :color="Number(d.percent) >= 90 ? 'negative' : Number(d.percent) >= 75 ? 'warning' : 'teal-5'"
                      />
                    </div>
                  </div>
                </div>

                <!-- Physical Disks -->
                <div v-if="physicalDisks.length > 0" class="q-mt-sm">
                  <div class="trmm-spec-lbl q-mb-xs">Unidades Físicas (SSD / HDD)</div>
                  <div class="row wrap" style="gap: 4px">
                    <q-chip
                      v-for="(pd, idx) in physicalDisks"
                      :key="idx"
                      dense
                      size="sm"
                      icon="storage"
                      :color="$q.dark.isActive ? 'blue-grey-9' : 'blue-grey-2'"
                      :text-color="$q.dark.isActive ? 'white' : 'dark'"
                    >
                      {{ pd }}
                    </q-chip>
                  </div>
                </div>
              </q-card-section>
            </q-card>

            <!-- Connected Monitors / Displays Card (for PCs or when clicking a Monitor itself) -->
            <q-card
              v-if="connectedMonitors.length > 0 || currentItem.category === 'monitor'"
              flat
              bordered
              :class="$q.dark.isActive ? 'bg-grey-10' : 'bg-white'"
              style="border-radius: 10px"
            >
              <q-card-section class="q-py-xs q-px-md row items-center justify-between" style="border-bottom: 1px solid rgba(148,163,184,0.16)">
                <div class="row items-center" style="gap: 6px">
                  <q-icon name="monitor" color="indigo-4" size="18px" />
                  <span class="text-subtitle2 text-weight-bold">
                    {{ currentItem.category === "monitor" ? "Especificações Completas do Monitor (EDID) &amp; Computador Conectado" : `Monitores / Telas Conectadas (${connectedMonitors.length})` }}
                  </span>
                </div>
                <q-badge
                  v-if="currentItem.category === 'monitor'"
                  :color="extraDataObj.is_internal ? 'blue-grey-7' : extraDataObj.is_tv ? 'amber-9' : 'indigo-7'"
                  text-color="white"
                >
                  {{ currentItem.asset_subtype || (extraDataObj.is_internal ? "Tela Integrada (Notebook)" : "Monitor Externo") }}
                </q-badge>
              </q-card-section>
              <q-card-section class="q-pa-sm q-gutter-y-sm">
                <template v-if="currentItem.category === 'monitor'">
                  <!-- Highlighted Linked Computer Box -->
                  <div
                    class="q-pa-sm"
                    style="border-radius: 8px; background: rgba(101, 155, 94, 0.12); border: 1px solid rgba(101, 155, 94, 0.4)"
                  >
                    <div class="row items-center justify-between q-mb-xs">
                      <div class="row items-center" style="gap: 6px">
                        <q-icon name="computer" style="color: #659B5E" size="18px" />
                        <span class="text-caption text-weight-bold text-uppercase" style="color: #99DDC8">
                          Computador Onde Este Monitor Está Conectado
                        </span>
                      </div>
                      <q-badge
                        v-if="linkedPcInfo?.status"
                        :color="linkedPcInfo.status === 'online' ? 'positive' : linkedPcInfo.status === 'overdue' ? 'deep-orange' : 'warning'"
                        :text-color="linkedPcInfo.status === 'offline' ? 'black' : 'white'"
                      >
                        PC {{ linkedPcInfo.status === "online" ? "Online" : linkedPcInfo.status === "overdue" ? "Vencido" : "Offline" }}
                      </q-badge>
                    </div>
                    <div class="row q-col-gutter-xs">
                      <div class="col-6 col-sm-4">
                        <div class="trmm-spec-field">
                          <span class="trmm-spec-lbl">Máquina / Hostname</span>
                          <span class="trmm-spec-val text-teal-3">{{ linkedPcInfo?.hostname || "—" }}</span>
                        </div>
                      </div>
                      <div class="col-6 col-sm-4">
                        <div class="trmm-spec-field">
                          <span class="trmm-spec-lbl">IP do Computador</span>
                          <span class="trmm-spec-val">{{ linkedPcInfo?.ip || "—" }}</span>
                        </div>
                      </div>
                      <div class="col-6 col-sm-4">
                        <div class="trmm-spec-field">
                          <span class="trmm-spec-lbl">Posição da Tela</span>
                          <span class="trmm-spec-val">
                            Tela {{ linkedPcInfo?.screen_index || 1 }} de {{ linkedPcInfo?.total_screens || 1 }}
                          </span>
                        </div>
                      </div>
                      <div class="col-6 col-sm-4">
                        <div class="trmm-spec-field">
                          <span class="trmm-spec-lbl">Modelo do Computador</span>
                          <span class="trmm-spec-val">{{ linkedPcInfo?.model || "—" }}</span>
                        </div>
                      </div>
                      <div class="col-6 col-sm-4">
                        <div class="trmm-spec-field">
                          <span class="trmm-spec-lbl">Usuário / Setor do PC</span>
                          <span class="trmm-spec-val">{{ [linkedPcInfo?.user, linkedPcInfo?.sector].filter(Boolean).join(" • ") || "—" }}</span>
                        </div>
                      </div>
                      <div class="col-6 col-sm-4">
                        <div class="trmm-spec-field">
                          <span class="trmm-spec-lbl">Patrimônio do PC</span>
                          <span class="trmm-spec-val">{{ linkedPcInfo?.patrimonio || "Não definido" }}</span>
                        </div>
                      </div>
                    </div>
                  </div>

                  <!-- Complete EDID Technical Specs -->
                  <div class="row q-col-gutter-xs">
                    <div class="col-6 col-sm-4">
                      <div class="trmm-spec-field">
                        <span class="trmm-spec-lbl">Polegadas / Dimensões</span>
                        <span class="trmm-spec-val">
                          {{ String(extraDataObj.size_label || "—") }}
                          <span v-if="extraDataObj.physical_dims"> ({{ String(extraDataObj.physical_dims) }})</span>
                        </span>
                      </div>
                    </div>
                    <div class="col-6 col-sm-4">
                      <div class="trmm-spec-field">
                        <span class="trmm-spec-lbl">Resolução Nativa / Taxa</span>
                        <span class="trmm-spec-val">
                          {{ String(extraDataObj.resolution_display || extraDataObj.resolution || "—") }}
                          <span v-if="Number(extraDataObj.max_hz || 0) > Number(extraDataObj.refresh_hz || 0)">
                            (máx {{ extraDataObj.max_hz }}Hz)
                          </span>
                        </span>
                      </div>
                    </div>
                    <div class="col-6 col-sm-4">
                      <div class="trmm-spec-field">
                        <span class="trmm-spec-lbl">Conexão / Sinal</span>
                        <span class="trmm-spec-val">
                          {{ String(extraDataObj.connection || "—") }}
                          {{ extraDataObj.digital === true ? "• Digital" : extraDataObj.digital === false ? "• Analógico" : "" }}
                        </span>
                      </div>
                    </div>
                    <div class="col-6 col-sm-4">
                      <div class="trmm-spec-field">
                        <span class="trmm-spec-lbl">Fabricação (Ano / Sem.)</span>
                        <span class="trmm-spec-val">
                          {{ extraDataObj.manufacture_year ? `${extraDataObj.manufacture_year}${extraDataObj.manufacture_week ? ` (Sem. ${extraDataObj.manufacture_week})` : ""}` : "—" }}
                        </span>
                      </div>
                    </div>
                    <div class="col-6 col-sm-4">
                      <div class="trmm-spec-field">
                        <span class="trmm-spec-lbl">Código EDID / Produto</span>
                        <span class="trmm-spec-val">
                          {{ [extraDataObj.mfg_code, extraDataObj.product_code].filter(Boolean).join("-") || "—" }}
                        </span>
                      </div>
                    </div>
                    <div v-if="extraDataObj.panel_oem || extraDataObj.panel_code" class="col-6 col-sm-4">
                      <div class="trmm-spec-field">
                        <span class="trmm-spec-lbl">Painel LCD (OEM)</span>
                        <span class="trmm-spec-val">
                          {{ [extraDataObj.panel_oem, extraDataObj.panel_code].filter(Boolean).join(" • ") }}
                        </span>
                      </div>
                    </div>
                  </div>
                </template>
                <q-list v-else dense separator>
                  <q-item v-for="(m, idx) in connectedMonitors" :key="idx" class="q-px-xs">
                    <q-item-section avatar style="min-width: 32px">
                      <q-icon :name="m.is_internal ? 'laptop' : m.is_tv ? 'tv' : 'desktop_windows'" :color="m.is_internal ? 'blue-grey-4' : 'indigo-4'" size="20px" />
                    </q-item-section>
                    <q-item-section>
                      <q-item-label class="text-weight-bold">
                        {{ m.manufacturer }} {{ m.model }}
                        <q-badge v-if="m.patrimonio" color="teal-7" class="q-ml-xs">Pat: {{ m.patrimonio }}</q-badge>
                        <q-badge outline :color="m.is_internal ? 'grey-5' : 'indigo-4'" class="q-ml-xs" style="font-size: 9.5px">
                          {{ m.screen_kind || (m.is_internal ? "Tela Notebook" : "Externo") }}
                        </q-badge>
                      </q-item-label>
                      <q-item-label caption>
                        {{ m.size_label || (m.inches ? `${m.inches}"` : "") }}
                        <span v-if="m.physical_dims"> ({{ m.physical_dims }})</span>
                        <span v-if="m.connection"> &bull; {{ m.connection }}</span>
                        <span v-if="m.resolution_display || m.resolution"> &bull; {{ m.resolution_display || m.resolution }}</span>
                        <span v-if="m.serial_number"> &bull; S/N: {{ m.serial_number }}</span>
                        <span v-if="m.year"> &bull; Fab. {{ m.year }}</span>
                      </q-item-label>
                    </q-item-section>
                  </q-item>
                </q-list>
              </q-card-section>
            </q-card>

            <!-- Mobile Device Details Card -->
            <q-card
              v-if="currentItem.category === 'celular_mobile' && currentItem.mobile_presence"
              flat
              bordered
              :class="$q.dark.isActive ? 'bg-grey-10' : 'bg-white'"
              style="border-radius: 10px"
            >
              <q-card-section class="q-py-xs q-px-md row items-center justify-between" style="border-bottom: 1px solid rgba(148,163,184,0.16)">
                <div class="row items-center" style="gap: 6px">
                  <q-icon name="smartphone" color="pink-4" size="18px" />
                  <span class="text-subtitle2 text-weight-bold">Telemetria &amp; Presença Mobile</span>
                </div>
                <q-badge
                  :color="
                    currentItem.mobile_presence.presence_state === 'na_unidade'
                      ? 'positive'
                      : currentItem.mobile_presence.presence_state === 'fora_unidade'
                        ? 'deep-orange-8'
                        : 'blue-grey-7'
                  "
                  text-color="white"
                >
                  {{ currentItem.mobile_presence.presence_label }}
                </q-badge>
              </q-card-section>
              <q-card-section class="q-pa-sm">
                <div class="row q-col-gutter-xs">
                  <div class="col-6 col-sm-4">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Bateria</span>
                      <span class="trmm-spec-val">
                        {{ currentItem.mobile_presence.battery_percent !== null ? `${currentItem.mobile_presence.battery_percent}%` : "—" }}
                        {{ currentItem.mobile_presence.is_charging ? "⚡ Carregando" : "" }}
                      </span>
                    </div>
                  </div>
                  <div class="col-6 col-sm-4">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Wi-Fi / Rede</span>
                      <span class="trmm-spec-val">{{ currentItem.mobile_presence.wifi_ssid || currentItem.mobile_presence.network_type || "—" }}</span>
                    </div>
                  </div>
                  <div class="col-12 col-sm-4">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Linha / Chip</span>
                      <span class="trmm-spec-val">{{ currentItem.mobile_presence.phone_number || "—" }}</span>
                    </div>
                  </div>
                  <div class="col-12 col-sm-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">IMEI</span>
                      <span class="trmm-spec-val">{{ currentItem.mobile_presence.imei || "—" }}</span>
                    </div>
                  </div>
                  <div class="col-12 col-sm-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Diagnóstico de Presença</span>
                      <span class="trmm-spec-val">{{ currentItem.mobile_presence.presence_reason || "—" }}</span>
                    </div>
                  </div>
                </div>
              </q-card-section>
            </q-card>
          </div>

          <!-- Column 2: Network, Location, Patrimônio & History -->
          <div class="col-12 col-md-5 q-gutter-y-sm">
            <q-card
              flat
              bordered
              :class="$q.dark.isActive ? 'bg-grey-10' : 'bg-white'"
              style="border-radius: 10px"
            >
              <q-card-section class="q-py-xs q-px-md row items-center" style="gap: 6px; border-bottom: 1px solid rgba(148,163,184,0.16)">
                <q-icon name="lan" color="cyan-4" size="18px" />
                <span class="text-subtitle2 text-weight-bold">Rede, Localização &amp; Patrimônio</span>
              </q-card-section>
              <q-card-section class="q-pa-sm q-gutter-y-xs">
                <div class="row q-col-gutter-xs">
                  <div class="col-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Nº Patrimônio</span>
                      <span class="trmm-spec-val">{{ displayPatrimonio || "Não definido" }}</span>
                    </div>
                  </div>
                  <div class="col-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Setor / Localização</span>
                      <span class="trmm-spec-val">{{ displaySector }}</span>
                    </div>
                  </div>
                  <div class="col-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Responsável</span>
                      <span class="trmm-spec-val">{{ displayResponsible }}</span>
                    </div>
                  </div>
                  <div class="col-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Usuário Logado</span>
                      <span class="trmm-spec-val">{{ displayUser }}</span>
                    </div>
                  </div>
                  <div class="col-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">IP Local (LAN)</span>
                      <span class="trmm-spec-val">{{ displayIp }}</span>
                    </div>
                  </div>
                  <div class="col-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Endereço MAC</span>
                      <span class="trmm-spec-val">{{ displayMac }}</span>
                    </div>
                  </div>
                  <div v-if="displayPublicIp && displayPublicIp !== '—'" class="col-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">IP Público</span>
                      <span class="trmm-spec-val">{{ displayPublicIp }}</span>
                    </div>
                  </div>
                  <div v-if="displayAdLabel && displayAdLabel !== 'N/A'" class="col-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Active Directory</span>
                      <span class="trmm-spec-val">{{ displayAdLabel }}</span>
                    </div>
                  </div>
                  <div v-if="displayHasAgent" class="col-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Agente / Patches</span>
                      <span class="trmm-spec-val">
                        v{{ displayVersion || "—" }}
                        <span v-if="currentItem.has_patches_pending === true" class="text-primary"> • Patches pendentes</span>
                        <span v-if="displayNeedsReboot" class="text-orange-5"> • Reboot pendente</span>
                      </span>
                    </div>
                  </div>
                  <div v-if="displayLastSeen && displayLastSeen !== '—'" class="col-6">
                    <div class="trmm-spec-field">
                      <span class="trmm-spec-lbl">Última Resposta</span>
                      <span class="trmm-spec-val">{{ displayLastSeen }}</span>
                    </div>
                  </div>
                </div>
                <div v-if="currentItem.notes" class="trmm-spec-field q-mt-xs">
                  <span class="trmm-spec-lbl">Observações</span>
                  <span class="trmm-spec-val" style="white-space: pre-wrap">{{ currentItem.notes }}</span>
                </div>
              </q-card-section>
            </q-card>

            <!-- Chronological History Card (Maintenance, Loans, Moves, Presence) -->
            <q-card
              flat
              bordered
              :class="$q.dark.isActive ? 'bg-grey-10' : 'bg-white'"
              style="border-radius: 10px"
            >
              <q-card-section class="q-py-xs q-px-md row items-center justify-between" style="border-bottom: 1px solid rgba(148,163,184,0.16)">
                <div class="row items-center" style="gap: 6px">
                  <q-icon name="history" color="amber-5" size="18px" />
                  <span class="text-subtitle2 text-weight-bold">Histórico de Manutenções &amp; Empréstimos</span>
                </div>
                <q-badge color="blue-grey-8" text-color="white">{{ combinedHistory.length }}</q-badge>
              </q-card-section>
              <q-list dense separator style="max-height: 240px; overflow-y: auto">
                <q-item v-for="(ev, idx) in combinedHistory" :key="idx" class="q-py-xs">
                  <q-item-section avatar style="min-width: 30px">
                    <q-icon :name="ev.icon" :color="ev.color" size="18px" />
                  </q-item-section>
                  <q-item-section>
                    <q-item-label class="text-caption text-weight-bold">{{ ev.title }}</q-item-label>
                    <q-item-label v-if="ev.detail" caption style="font-size: 11px">{{ ev.detail }}</q-item-label>
                    <q-item-label caption style="font-size: 10px; opacity: 0.75">
                      {{ ev.when }}<span v-if="ev.actor"> &bull; por {{ ev.actor }}</span>
                    </q-item-label>
                  </q-item-section>
                </q-item>
                <q-item v-if="!combinedHistory.length">
                  <q-item-section class="text-caption text-grey-6 text-center q-py-md">
                    Nenhuma manutenção, empréstimo ou movimentação registrada para este equipamento ainda.
                  </q-item-section>
                </q-item>
              </q-list>
            </q-card>
          </div>
        </div>
      </q-card-section>

      <q-separator />
      <q-card-actions align="right" class="q-px-md q-py-xs">
        <q-btn flat no-caps label="Fechar" @click="$emit('update:modelValue', false)" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import axios from "axios";
import { useQuasar } from "quasar";
import {
  updateEquipmentLifecycle,
  type EquipmentLifecycleInfo,
  type EquipmentHardwareSpecs,
  type LinkedPcInfo,
  type MonitorDisplayInfo,
  type MobilePresenceInfo,
} from "@/api/enhanced";
import { notifyError, notifySuccess } from "@/utils/notify";

export interface SpecModalItem {
  asset_id?: number | null;
  agent_id?: string | null;
  has_agent?: boolean;
  hostname?: string;
  name?: string;
  client_name?: string;
  site_name?: string;
  category?: string;
  category_label?: string;
  asset_subtype?: string;
  patrimonio?: string;
  sector_location?: string;
  responsible?: string;
  logged_username?: string;
  logged_in_username?: string;
  monitor_status?: string;
  status?: string;
  ad_label?: string;
  domain_name?: string;
  operating_system?: string;
  local_ips?: string;
  ip_address?: string;
  public_ip?: string;
  mac_address?: string;
  make_model?: string;
  manufacturer?: string;
  model_name?: string;
  serial_number?: string;
  version?: string;
  last_seen?: string;
  last_seen_formatted?: string;
  has_patches_pending?: boolean | null;
  needs_reboot?: boolean | null;
  notes?: string;
  monitors?: MonitorDisplayInfo[];
  mobile_presence?: MobilePresenceInfo | null;
  extra_data?: Record<string, unknown>;
  lifecycle?: EquipmentLifecycleInfo;
  hardware_specs?: EquipmentHardwareSpecs | null;
  linked_pc?: LinkedPcInfo | null;
  matched_agent_hostname?: string;
}

interface LiveAgentDetail {
  cpu_model?: string[];
  total_ram?: number;
  graphics?: string;
  disks?: Array<{
    device?: string;
    fstype?: string;
    total?: string;
    used?: string;
    free?: string;
    percent?: number;
  }>;
  physical_disks?: string[];
  operating_system?: string;
  make_model?: string;
  serial_number?: string;
  local_ips?: string;
  public_ip?: string;
  boot_time?: number | null;
  last_seen?: string;
  logged_username?: string;
  logged_in_username?: string;
  status?: string;
  version?: string;
  needs_reboot?: boolean;
  plat?: string;
  goarch?: string;
  wmi_detail?: Record<string, unknown>;
}

const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    item: SpecModalItem | null;
    initialAction?: "view" | "maintenance" | "loan" | null;
  }>(),
  {
    initialAction: "view",
  },
);

const emit = defineEmits<{
  (e: "update:modelValue", value: boolean): void;
  (e: "updated", updatedRow: Record<string, unknown>): void;
}>();

const $q = useQuasar();

const currentItem = ref<SpecModalItem | null>(null);
const liveAgent = ref<LiveAgentDetail | null>(null);
const loadingAgentDetail = ref(false);
const actionMode = ref<"maintenance" | "loan" | "return" | null>(null);
const savingLifecycle = ref(false);

const lcForm = ref({
  vendor: "",
  ticket: "",
  borrower: "",
  borrower_contact: "",
  reason: "",
  started_at: "",
  expected_return: "",
  note: "",
});

function todayIso(): string {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function emptyLifecycle(): EquipmentLifecycleInfo {
  return {
    state: "em_operacao",
    state_label: "Em Operação",
    vendor: "",
    ticket: "",
    borrower: "",
    borrower_contact: "",
    reason: "",
    started_at: "",
    started_at_br: "",
    expected_return: "",
    expected_return_br: "",
    days_elapsed: null,
    is_overdue: false,
    days_overdue: 0,
    summary_label: "",
    updated_by: "",
    updated_at: "",
    history: [],
  };
}

const activeLifecycle = computed<EquipmentLifecycleInfo>(() => {
  return currentItem.value?.lifecycle || emptyLifecycle();
});

const extraDataObj = computed<Record<string, unknown>>(() => {
  return (currentItem.value?.extra_data || {}) as Record<string, unknown>;
});

const linkedPcInfo = computed<LinkedPcInfo | null>(() => {
  if (currentItem.value?.linked_pc) return currentItem.value.linked_pc;
  const ex = extraDataObj.value;
  const host = currentItem.value?.matched_agent_hostname || String(ex.linked_agent_hostname || "");
  if (!host) return null;
  return {
    agent_id: String(ex.linked_agent_id || "") || null,
    hostname: host,
    ip: String(ex.linked_agent_ip || ""),
    patrimonio: String(ex.linked_agent_patrimonio || ""),
    sector: String(ex.linked_agent_sector || ""),
    user: String(ex.linked_agent_user || ""),
    model: String(ex.linked_agent_model || ""),
    status: "",
    screen_index: Number(ex.screen_index || 1),
    total_screens: Number(ex.total_screens_on_pc || 1),
  };
});

const displayName = computed(() => currentItem.value?.hostname || currentItem.value?.name || "Equipamento");
const displayPatrimonio = computed(() => String(currentItem.value?.patrimonio || "").trim());
const displaySector = computed(() => {
  const s = String(currentItem.value?.sector_location || "").trim();
  return s || "—";
});
const displayResponsible = computed(() => String(currentItem.value?.responsible || "").trim() || "—");
const displayUser = computed(() => {
  const u =
    liveAgent.value?.logged_in_username ||
    liveAgent.value?.logged_username ||
    currentItem.value?.logged_username ||
    currentItem.value?.logged_in_username ||
    "";
  return u && u !== "-" && u !== "None" ? u : "—";
});
const displayHasAgent = computed(() => Boolean(currentItem.value?.has_agent));

const displayIp = computed(() => {
  const ip =
    String(currentItem.value?.local_ips || currentItem.value?.ip_address || liveAgent.value?.local_ips || "").trim();
  return ip || "—";
});
const displayPublicIp = computed(() => {
  const ip = String(liveAgent.value?.public_ip || currentItem.value?.public_ip || "").trim();
  return ip || "—";
});
const displayMac = computed(() => String(currentItem.value?.mac_address || "").trim() || "—");
const displayAdLabel = computed(() => String(currentItem.value?.ad_label || "N/A"));

const displayMakeModel = computed(() => {
  if (currentItem.value?.make_model && currentItem.value.make_model !== "—") {
    return currentItem.value.make_model;
  }
  const m1 = String(currentItem.value?.manufacturer || "").trim();
  const m2 = String(currentItem.value?.model_name || "").trim();
  if (m1 || m2) {
    if (m1 && m2 && m2.toLowerCase().startsWith(m1.toLowerCase())) return m2;
    return `${m1} ${m2}`.trim();
  }
  const lm = String(liveAgent.value?.make_model || "").trim();
  return lm && lm.toLowerCase() !== "unknown make/model" ? lm : "—";
});

const displaySerial = computed(() => {
  const s = String(currentItem.value?.serial_number || liveAgent.value?.serial_number || "").trim();
  if (!s || ["—", "n/a", "unknown", "default string", "to be filled by o.e.m."].includes(s.toLowerCase())) {
    return "—";
  }
  return s;
});

const displayOs = computed(() => {
  return String(liveAgent.value?.operating_system || currentItem.value?.operating_system || "—").trim() || "—";
});

const displayVersion = computed(() => {
  return String(liveAgent.value?.version || currentItem.value?.version || currentItem.value?.hardware_specs?.version || "").trim();
});

const displayNeedsReboot = computed(() => {
  if (liveAgent.value && typeof liveAgent.value.needs_reboot === "boolean") {
    return liveAgent.value.needs_reboot;
  }
  return Boolean(currentItem.value?.needs_reboot || currentItem.value?.hardware_specs?.needs_reboot);
});

const displayLastSeen = computed(() => {
  if (currentItem.value?.last_seen_formatted && currentItem.value.last_seen_formatted !== "—") {
    return currentItem.value.last_seen_formatted;
  }
  const iso = liveAgent.value?.last_seen || currentItem.value?.last_seen || currentItem.value?.hardware_specs?.last_seen || "";
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("pt-BR");
});

const agentStatusLabel = computed(() => {
  const st = String(liveAgent.value?.status || currentItem.value?.monitor_status || currentItem.value?.status || "").toLowerCase();
  if (st === "online") return "Agente Online";
  if (st === "overdue") return "Agente Vencido";
  return "Agente Offline";
});

const agentStatusColor = computed(() => {
  const st = String(liveAgent.value?.status || currentItem.value?.monitor_status || currentItem.value?.status || "").toLowerCase();
  if (st === "online") return "positive";
  if (st === "overdue") return "deep-orange";
  return "warning";
});

const categoryIcon = computed(() => {
  const cat = currentItem.value?.category || "";
  if (cat === "monitor") return "monitor";
  if (cat === "celular_mobile") return "smartphone";
  if (cat === "equipamento_medico") return "medical_services";
  if (cat === "ativo_rede") return "router";
  if (cat === "passivo_rede") return "settings_ethernet";
  if (cat === "impressora_periferico") return "print";
  if (cat === "em_manutencao") return "build_circle";
  if (cat === "emprestado") return "handshake";
  return "computer";
});

const cpuDisplay = computed(() => {
  const list = liveAgent.value?.cpu_model || currentItem.value?.hardware_specs?.cpu_model || [];
  if (Array.isArray(list) && list.length > 0) {
    return list.filter(Boolean).join(" / ");
  }
  return "";
});

const ramDisplay = computed(() => {
  const gb = Number(liveAgent.value?.total_ram || currentItem.value?.hardware_specs?.total_ram_gb || 0);
  if (!gb || Number.isNaN(gb)) return "";
  return `${Math.round(gb)} GB RAM`;
});

const graphicsDisplay = computed(() => {
  const g = String(liveAgent.value?.graphics || currentItem.value?.hardware_specs?.graphics || "").trim();
  return g && g.toLowerCase() !== "unknown" ? g : "";
});

const diskPartitions = computed(() => {
  if (Array.isArray(liveAgent.value?.disks) && liveAgent.value.disks.length > 0) {
    return liveAgent.value.disks;
  }
  return [];
});

const physicalDisks = computed(() => {
  const raw = liveAgent.value?.physical_disks || currentItem.value?.hardware_specs?.physical_disks || [];
  return Array.isArray(raw) ? raw.filter(Boolean) : [];
});

const connectedMonitors = computed<MonitorDisplayInfo[]>(() => {
  return Array.isArray(currentItem.value?.monitors) ? currentItem.value.monitors : [];
});

function flattenWmi(section: unknown): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  if (!section) return out;
  const arr = Array.isArray(section) ? section : [section];
  for (const item of arr) {
    if (Array.isArray(item)) {
      for (const sub of item) {
        if (sub && typeof sub === "object") Object.assign(out, sub);
      }
    } else if (item && typeof item === "object") {
      Object.assign(out, item);
    }
  }
  return out;
}

const biosDisplay = computed(() => {
  const wmi = liveAgent.value?.wmi_detail;
  if (!wmi || typeof wmi !== "object") return "";
  const bios = flattenWmi(wmi.bios);
  const board = flattenWmi(wmi.base_board);
  const parts: string[] = [];
  const bVer = String(bios.SMBIOSBIOSVersion || bios.Version || "").trim();
  const bManuf = String(bios.Manufacturer || "").trim();
  if (bManuf || bVer) parts.push(`BIOS: ${[bManuf, bVer].filter(Boolean).join(" ")}`);
  const mbProd = String(board.Product || "").trim();
  if (mbProd && mbProd.toLowerCase() !== "default string") parts.push(`Placa: ${mbProd}`);
  return parts.join(" • ");
});

const uptimeDisplay = computed(() => {
  const bt = Number(liveAgent.value?.boot_time || currentItem.value?.hardware_specs?.boot_time || 0);
  if (!bt) return "";
  const bootMs = bt * 1000;
  const diffSec = Math.max(0, Math.floor((Date.now() - bootMs) / 1000));
  const days = Math.floor(diffSec / 86400);
  const hrs = Math.floor((diffSec % 86400) / 3600);
  const mins = Math.floor((diffSec % 3600) / 60);
  const bootStr = new Date(bootMs).toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
  return `${days > 0 ? `${days}d ` : ""}${hrs}h ${mins}m (Boot: ${bootStr})`;
});

const combinedHistory = computed(() => {
  const list: Array<{ icon: string; color: string; title: string; detail: string; when: string; actor: string }> = [];

  for (const h of activeLifecycle.value.history || []) {
    if (h.action === "start_maintenance" || h.state === "manutencao") {
      list.push({
        icon: "build_circle",
        color: "deep-orange-5",
        title: `Enviado p/ Manutenção${h.person_or_vendor ? ` — ${h.person_or_vendor}` : ""}`,
        detail: [h.ticket ? `OS: ${h.ticket}` : "", h.reason || "", h.expected_return ? `Prev: ${h.expected_return}` : ""]
          .filter(Boolean)
          .join(" • "),
        when: h.label || h.at,
        actor: h.actor || "",
      });
    } else if (h.action === "start_loan" || h.state === "emprestado") {
      list.push({
        icon: "handshake",
        color: "purple-4",
        title: `Emprestado para ${h.person_or_vendor || "Colaborador"}`,
        detail: [h.ticket || "", h.reason || "", h.expected_return ? `Devolução prev: ${h.expected_return}` : ""]
          .filter(Boolean)
          .join(" • "),
        when: h.label || h.at,
        actor: h.actor || "",
      });
    } else {
      list.push({
        icon: "assignment_return",
        color: "positive",
        title: `Retorno à Operação${h.person_or_vendor ? ` (de ${h.person_or_vendor})` : ""}`,
        detail: h.reason || "",
        when: h.label || h.at,
        actor: h.actor || "",
      });
    }
  }

  // Also include monitor movement history or mobile presence history
  const mh = extraDataObj.value.movement_history;
  if (Array.isArray(mh)) {
    for (const m of mh as Array<Record<string, unknown>>) {
      list.push({
        icon: "swap_horiz",
        color: "indigo-4",
        title: String(m.event || "Movimentação de monitor"),
        detail: "",
        when: String(m.label || m.at || ""),
        actor: "",
      });
    }
  }
  const ph = currentItem.value?.mobile_presence?.presence_history;
  if (Array.isArray(ph)) {
    for (const p of ph) {
      list.push({
        icon: p.state === "na_unidade" ? "check_circle" : "outbound",
        color: p.state === "na_unidade" ? "positive" : "deep-orange-5",
        title: p.event,
        detail: "",
        when: p.label || p.at,
        actor: "",
      });
    }
  }
  return list;
});

function openActionForm(mode: "maintenance" | "loan" | "return") {
  const lc = activeLifecycle.value;
  actionMode.value = mode;
  if (mode === "maintenance") {
    lcForm.value = {
      vendor: lc.state === "manutencao" ? lc.vendor : "",
      ticket: lc.state === "manutencao" ? lc.ticket : "",
      borrower: "",
      borrower_contact: "",
      reason: lc.state === "manutencao" ? lc.reason : "",
      started_at: (lc.state === "manutencao" && lc.started_at) || todayIso(),
      expected_return: lc.state === "manutencao" ? lc.expected_return : "",
      note: "",
    };
  } else if (mode === "loan") {
    lcForm.value = {
      vendor: "",
      ticket: "",
      borrower: lc.state === "emprestado" ? lc.borrower : "",
      borrower_contact: lc.state === "emprestado" ? lc.borrower_contact : "",
      reason: lc.state === "emprestado" ? lc.reason : "",
      started_at: (lc.state === "emprestado" && lc.started_at) || todayIso(),
      expected_return: lc.state === "emprestado" ? lc.expected_return : "",
      note: "",
    };
  } else {
    lcForm.value.note = "";
  }
}

async function submitLifecycleAction() {
  if (!currentItem.value || !actionMode.value) return;
  if (actionMode.value === "loan" && !lcForm.value.borrower.trim()) {
    notifyError("Informe o nome da pessoa para quem o equipamento será emprestado.");
    return;
  }

  savingLifecycle.value = true;
  try {
    const action =
      actionMode.value === "maintenance"
        ? "start_maintenance"
        : actionMode.value === "loan"
          ? "start_loan"
          : "return_operation";

    const res = await updateEquipmentLifecycle({
      asset_id: currentItem.value.asset_id ?? undefined,
      agent_id: currentItem.value.agent_id ?? undefined,
      action,
      vendor: lcForm.value.vendor.trim(),
      ticket: lcForm.value.ticket.trim(),
      borrower: lcForm.value.borrower.trim(),
      borrower_contact: lcForm.value.borrower_contact.trim(),
      reason: lcForm.value.reason.trim(),
      started_at: lcForm.value.started_at,
      expected_return: lcForm.value.expected_return,
      note: lcForm.value.note.trim(),
    });

    currentItem.value = {
      ...currentItem.value,
      asset_id: res.item?.asset_id ?? currentItem.value.asset_id,
      lifecycle: res.lifecycle,
      operational_status: res.item?.operational_status,
      extra_data: res.item?.extra_data ?? currentItem.value.extra_data,
    } as SpecModalItem;

    actionMode.value = null;
    notifySuccess(
      action === "start_maintenance"
        ? "Equipamento marcado como Em Manutenção!"
        : action === "start_loan"
          ? `Empréstimo registrado para ${lcForm.value.borrower.trim()}!`
          : "Retorno à operação normal registrado!",
    );
    emit("updated", (res.item || {}) as unknown as Record<string, unknown>);
  } catch (e: unknown) {
    const msg =
      e && typeof e === "object" && "response" in e
        ? String((e as { response?: { data?: { error?: string } } }).response?.data?.error || "")
        : "";
    notifyError(msg || "Erro ao atualizar situação do equipamento.");
  } finally {
    savingLifecycle.value = false;
  }
}

async function fetchLiveAgentDetails(agentId: string) {
  loadingAgentDetail.value = true;
  liveAgent.value = null;
  try {
    const { data } = await axios.get(`/agents/${agentId}/`);
    liveAgent.value = data || null;
  } catch {
    liveAgent.value = null;
  } finally {
    loadingAgentDetail.value = false;
  }
}

watch(
  () => [props.modelValue, props.item, props.initialAction] as const,
  ([open, newItem, initAct]) => {
    if (!open || !newItem) {
      actionMode.value = null;
      return;
    }
    currentItem.value = { ...newItem };
    liveAgent.value = null;
    if (initAct === "maintenance") {
      openActionForm("maintenance");
    } else if (initAct === "loan") {
      openActionForm("loan");
    } else {
      actionMode.value = null;
    }
    if (newItem.agent_id && newItem.has_agent !== false) {
      fetchLiveAgentDetails(newItem.agent_id);
    }
  },
  { immediate: true },
);

function printSpecSheet() {
  if (!currentItem.value) return;
  const w = window.open("", "_blank");
  if (!w) {
    notifyError("Desbloqueie pop-ups no navegador para imprimir a ficha / termo.");
    return;
  }
  const esc = (v: unknown) =>
    String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const lc = activeLifecycle.value;
  const nowStr = new Date().toLocaleString("pt-BR");
  const docTitle =
    lc.state === "emprestado"
      ? "TERMO DE RESPONSABILIDADE E EMPRÉSTIMO DE EQUIPAMENTO"
      : lc.state === "manutencao"
        ? "FICHA DE ENVIO PARA MANUTENÇÃO / ASSISTÊNCIA TÉCNICA"
        : "FICHA TÉCNICA COMPLETA DE EQUIPAMENTO — INVENTÁRIO TI";

  const disksHtml = diskPartitions.value.length
    ? diskPartitions.value
        .map((d) => `${esc(d.device)} ${esc(d.used)} / ${esc(d.total)} (${esc(d.percent)}%)`)
        .join("<br>")
    : physicalDisks.value.length
      ? physicalDisks.value.map((p) => esc(p)).join("<br>")
      : "—";

  const linkedPcPrintHtml =
    currentItem.value.category === "monitor" && linkedPcInfo.value
      ? `<div class="sec">
          <div class="sec-title">Computador Onde Este Monitor Está Conectado &amp; Dados EDID</div>
          <div class="grid2">
            <div><span class="lbl">Computador (Hostname):</span> <b>${esc(linkedPcInfo.value.hostname || "—")}</b></div>
            <div><span class="lbl">IP do Computador:</span> ${esc(linkedPcInfo.value.ip || "—")}</div>
            <div><span class="lbl">Modelo do Computador:</span> ${esc(linkedPcInfo.value.model || "—")}</div>
            <div><span class="lbl">Posição / Patrimônio PC:</span> Tela ${esc(linkedPcInfo.value.screen_index)} de ${esc(linkedPcInfo.value.total_screens)} &bull; Pat PC: ${esc(linkedPcInfo.value.patrimonio || "—")}</div>
            <div><span class="lbl">Polegadas / Dimensões:</span> ${esc(extraDataObj.value.size_label || "—")}${extraDataObj.value.physical_dims ? ` (${esc(extraDataObj.value.physical_dims)})` : ""}</div>
            <div><span class="lbl">Resolução / Conexão:</span> ${esc(extraDataObj.value.resolution_display || extraDataObj.value.resolution || "—")} &bull; ${esc(extraDataObj.value.connection || "—")}</div>
            <div><span class="lbl">Fabricação / Código EDID:</span> ${extraDataObj.value.manufacture_year ? esc(extraDataObj.value.manufacture_year) : "—"} &bull; ${esc([extraDataObj.value.mfg_code, extraDataObj.value.product_code].filter(Boolean).join("-") || "—")}</div>
            <div><span class="lbl">Tipo / Painel OEM:</span> ${esc(currentItem.value.asset_subtype || "Monitor")}${extraDataObj.value.panel_oem ? ` (${esc(extraDataObj.value.panel_oem)})` : ""}</div>
          </div>
        </div>`
      : "";

  const monsHtml = connectedMonitors.value.length
    ? connectedMonitors.value
        .map(
          (m) =>
            `<li><b>${esc(m.manufacturer)} ${esc(m.model)}</b>${m.size_label ? ` (${esc(m.size_label)})` : ""}${m.connection ? ` • ${esc(m.connection)}` : ""}${m.resolution_display || m.resolution ? ` • ${esc(m.resolution_display || m.resolution)}` : ""}${m.serial_number ? ` • S/N: ${esc(m.serial_number)}` : ""}${m.patrimonio ? ` • Pat: ${esc(m.patrimonio)}` : ""}</li>`,
        )
        .join("")
    : "";

  const lcBlockHtml =
    lc.state === "emprestado"
      ? `<div class="lc-box lc-loan">
          <div class="lc-title">DADOS DO EMPRÉSTIMO &amp; RESPONSABILIDADE</div>
          <div class="grid2">
            <div><span class="lbl">Emprestado para (Pessoa):</span> <b>${esc(lc.borrower || "—")}</b></div>
            <div><span class="lbl">Setor / Contato / Doc.:</span> ${esc(lc.borrower_contact || "—")}</div>
            <div><span class="lbl">Data do Empréstimo:</span> <b>${esc(lc.started_at_br || "—")}</b></div>
            <div><span class="lbl">Previsão de Devolução:</span> <b>${esc(lc.expected_return_br || "Indeterminada")}</b>${lc.is_overdue ? ' <span class="badge-red">ATRASADO</span>' : ""}</div>
            <div style="grid-column: span 2"><span class="lbl">Motivo / Local de Uso:</span> ${esc(lc.reason || "—")}</div>
          </div>
          <p class="legal">Declaro ter recebido o equipamento especificado neste documento em perfeitas condições de uso e funcionamento, comprometendo-me a zelar pela sua guarda, integridade e devolução ao setor de TI na data acordada ou sempre que solicitado.</p>
        </div>`
      : lc.state === "manutencao"
        ? `<div class="lc-box lc-maint">
            <div class="lc-title">DADOS DA MANUTENÇÃO / ASSISTÊNCIA TÉCNICA</div>
            <div class="grid2">
              <div><span class="lbl">Assistência / Técnico:</span> <b>${esc(lc.vendor || "—")}</b></div>
              <div><span class="lbl">Nº OS / Chamado:</span> <b>${esc(lc.ticket || "—")}</b></div>
              <div><span class="lbl">Data de Envio:</span> <b>${esc(lc.started_at_br || "—")}</b></div>
              <div><span class="lbl">Previsão de Retorno:</span> <b>${esc(lc.expected_return_br || "—")}</b>${lc.is_overdue ? ' <span class="badge-red">ATRASADO</span>' : ""}</div>
              <div style="grid-column: span 2"><span class="lbl">Defeito / Motivo Relatado:</span> ${esc(lc.reason || "—")}</div>
            </div>
          </div>`
        : "";

  const signaturesHtml =
    lc.state === "emprestado" || lc.state === "manutencao"
      ? `<div class="sigs">
          <div class="sig-box"><div class="sig-line"></div><div><b>Entrega — TI / Infraestrutura</b></div><div class="sig-sub">Data: ____/____/______</div></div>
          <div class="sig-box"><div class="sig-line"></div><div><b>${lc.state === "emprestado" ? esc(lc.borrower || "Beneficiário / Recebedor") : esc(lc.vendor || "Assistência Técnica")}</b></div><div class="sig-sub">Assinatura de Recebimento</div></div>
          <div class="sig-box"><div class="sig-line"></div><div><b>Conferência na Devolução (TI)</b></div><div class="sig-sub">Data: ____/____/______ &bull; [ ] OK &nbsp; [ ] Avaria</div></div>
        </div>`
      : "";

  w.document.write(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
    <title>${esc(docTitle)} — ${esc(displayName.value)}</title>
    <style>
      @page { size: portrait; margin: 12mm; }
      body { font-family: "Segoe UI", Arial, sans-serif; color: #090C0B; margin: 16px; font-size: 11.5px; }
      .hdr { background: linear-gradient(135deg, #1E332F 0%, #283F3B 100%); color: #fff; padding: 14px 18px; border-radius: 8px; border-bottom: 4px solid #659B5E; display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
      .hdr h1 { margin: 0 0 3px; font-size: 15px; letter-spacing: 0.02em; }
      .hdr .sub { font-size: 10.5px; color: #99DDC8; }
      .pat { background: #659B5E; color: #fff; padding: 5px 10px; border-radius: 6px; font-weight: 700; font-size: 12px; white-space: nowrap; }
      .sec { border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px 12px; margin-bottom: 12px; }
      .sec-title { font-size: 11px; font-weight: 700; text-transform: uppercase; color: #283F3B; border-bottom: 1px solid #e2e8f0; padding-bottom: 4px; margin-bottom: 8px; }
      .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 14px; }
      .lbl { color: #475569; font-weight: 600; }
      .lc-box { border-radius: 8px; padding: 10px 12px; margin-bottom: 12px; }
      .lc-loan { border: 2px solid #7c3aed; background: #f5f3ff; }
      .lc-maint { border: 2px solid #ea580c; background: #fff7ed; }
      .lc-title { font-weight: 800; font-size: 11.5px; margin-bottom: 6px; color: #1e293b; }
      .badge-red { background: #dc2626; color: #fff; padding: 1px 6px; border-radius: 4px; font-size: 9.5px; font-weight: 700; }
      .legal { font-size: 10px; color: #334155; margin: 8px 0 0; line-height: 1.45; }
      .sigs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-top: 34px; text-align: center; font-size: 10.5px; }
      .sig-line { border-top: 1px solid #0f172a; margin-bottom: 5px; }
      .sig-sub { font-size: 9.5px; color: #475569; margin-top: 2px; }
      .foot { margin-top: 18px; font-size: 9.5px; color: #64748b; text-align: right; border-top: 1px solid #e2e8f0; padding-top: 6px; }
      ul { margin: 4px 0 0 18px; padding: 0; }
      @media print { body { margin: 0; } }
    </style></head><body>
    <div class="hdr">
      <div>
        <h1>${esc(docTitle)}</h1>
        <div class="sub">Suporte CRD &bull; ${esc(currentItem.value.client_name || "—")} / ${esc(currentItem.value.site_name || "—")} &bull; Emitido em ${esc(nowStr)}</div>
      </div>
      <div class="pat">${displayPatrimonio.value ? `PAT: ${esc(displayPatrimonio.value)}` : esc(displayName.value)}</div>
    </div>
    ${lcBlockHtml}
    <div class="sec">
      <div class="sec-title">Identificação &amp; Especificações do Equipamento</div>
      <div class="grid2">
        <div><span class="lbl">Equipamento / Hostname:</span> <b>${esc(displayName.value)}</b></div>
        <div><span class="lbl">Classificação / Subtipo:</span> ${esc(currentItem.value.category_label || "—")} (${esc(currentItem.value.asset_subtype || "—")})</div>
        <div><span class="lbl">Fabricante / Modelo:</span> ${esc(displayMakeModel.value)}</div>
        <div><span class="lbl">Nº de Série:</span> ${esc(displaySerial.value)}</div>
        <div><span class="lbl">Processador (CPU):</span> ${esc(cpuDisplay.value || "—")}</div>
        <div><span class="lbl">Memória RAM:</span> ${esc(ramDisplay.value || "—")}</div>
        <div><span class="lbl">Placa de Vídeo (GPU):</span> ${esc(graphicsDisplay.value || "—")}</div>
        <div><span class="lbl">Sistema Operacional:</span> ${esc(displayOs.value)}</div>
        <div><span class="lbl">Armazenamento:</span><br>${disksHtml}</div>
        <div><span class="lbl">Rede (IP / MAC):</span><br>IP: ${esc(displayIp.value)}<br>MAC: ${esc(displayMac.value)}</div>
        <div><span class="lbl">Setor / Localização:</span> ${esc(displaySector.value)}</div>
        <div><span class="lbl">Responsável / Usuário:</span> ${esc(displayResponsible.value)} (${esc(displayUser.value)})</div>
      </div>
      ${currentItem.value.notes ? `<div style="margin-top:8px"><span class="lbl">Observações:</span> ${esc(currentItem.value.notes)}</div>` : ""}
    </div>
    ${linkedPcPrintHtml}
    ${monsHtml ? `<div class="sec"><div class="sec-title">Monitores / Telas Conectadas (${connectedMonitors.value.length})</div><ul>${monsHtml}</ul></div>` : ""}
    ${signaturesHtml}
    <div class="foot">Documento gerado oficialmente pelo sistema Suporte CRD (Inventário &amp; Gestão de TI) em ${esc(nowStr)}.</div>
    <script>window.onload = function() { window.print(); };<\/script>
  </body></html>`);
  w.document.close();
}
</script>

<style scoped>
.trmm-spec-card {
  width: 960px;
  max-width: 96vw;
  max-height: 92vh;
  border-radius: 12px;
  overflow: hidden;
}

.trmm-spec-card--dark {
  background: #121820;
}

.trmm-spec-card--light {
  background: #f8fafc;
}

.trmm-spec-hdr {
  flex: 0 0 auto;
  background: linear-gradient(135deg, #1E332F 0%, #283F3B 100%);
}

.trmm-spec-icon-box {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  background: rgba(153, 221, 200, 0.14);
  border: 1px solid rgba(153, 221, 200, 0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.trmm-lc-panel {
  border-radius: 10px;
  border: 1px solid rgba(148, 163, 184, 0.25);
}

.trmm-lc-panel--loan {
  background: rgba(147, 51, 234, 0.14);
  border-color: rgba(168, 85, 247, 0.55);
}

.trmm-lc-panel--maint {
  background: rgba(234, 88, 12, 0.14);
  border-color: rgba(249, 115, 22, 0.55);
}

.trmm-lc-panel--normal-dark {
  background: rgba(40, 63, 59, 0.3);
  border-color: rgba(153, 221, 200, 0.25);
}

.trmm-lc-panel--normal-light {
  background: rgba(101, 155, 94, 0.08);
  border-color: rgba(101, 155, 94, 0.3);
}

.trmm-spec-field {
  display: flex;
  flex-direction: column;
  padding: 5px 8px;
  border-radius: 6px;
  background: rgba(148, 163, 184, 0.08);
  height: 100%;
}

.trmm-spec-lbl {
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  color: #94a3b8;
}

.trmm-spec-val {
  font-size: 12.5px;
  font-weight: 600;
  word-break: break-word;
}
</style>
