import axios from "axios";
import { ref } from "vue";
import { getBaseUrl } from "@/boot/axios";
import { useAuthStore } from "@/stores/auth";

export const fleetDomainMap = ref<Record<string, { part_of_domain: boolean; domain: string }>>({});
export const fleetOutsideAdIds = ref<string[]>([]);
export const fleetInsideAdIds = ref<string[]>([]);

// ============================================================================
// Enhanced Tactical RMM API Client (Telemetry, Security/EDR, Network, Self-Heal, Winget, AI & Fleet KPIs)
// ============================================================================

export interface LiveTelemetrySnapshot {
  agent_id: string;
  hostname: string;
  platform: string;
  architecture?: string;
  cpu_load_percent: number;
  cpu_per_core?: number[];
  cpu_cores_logical?: number;
  ram_total_mb: number;
  ram_used_mb: number;
  ram_free_mb: number;
  ram_used_percent: number;
  disk_metrics?: Array<{
    mountpoint: string;
    fstype: string;
    total_gb: number;
    used_gb: number;
    free_gb: number;
    used_percent: number;
  }>;
  net_bytes_sent?: number;
  net_bytes_recv?: number;
  smart_health?: Array<{
    model: string;
    serial_number: string;
    status: string;
    media_type: string;
  }>;
  uptime_seconds?: number;
  needs_reboot: boolean;
  process_count?: number;
  cached_fallback?: boolean;
  timestamp?: string;
}

export interface SecurityAuditReport {
  agent_id: string;
  hostname: string;
  platform: string;
  security_score: number;
  antivirus_enabled: boolean;
  antivirus_name: string;
  realtime_protection: boolean;
  firewall_enabled: boolean;
  firewall_profiles: Array<{ name: string; enabled: boolean }>;
  disk_encrypted: boolean;
  encryption_detail: string;
  uac_enabled: boolean;
  rdp_enabled: boolean;
  smbv1_enabled: boolean;
  suspicious_processes: Array<{
    pid: number;
    name: string;
    reason: string;
    mem_mb: number;
    cpu_pct: string;
  }>;
  high_risk_open_ports: number[];
  local_admins: string[];
  startup_items_count: number;
  recommendations: string[];
  timestamp: string;
}

export interface NetConnectionInfo {
  protocol: string;
  local_addr: string;
  local_port: number;
  remote_addr: string;
  remote_port: number;
  state: string;
  pid: number;
  process: string;
}

export interface PortScanResult {
  host: string;
  open_ports: Array<{
    port: number;
    protocol: string;
    service: string;
    latency_ms: number;
  }>;
  scanned_count: number;
  duration_ms: number;
}

export interface NetDiagReport {
  target: string;
  dns_resolved_ips: string[];
  dns_latency_ms: number;
  ping_success: boolean;
  ping_output: string;
  tcp_80_reachable: boolean;
  tcp_443_reachable: boolean;
  local_ips: string[];
  public_ip: string;
  timestamp: string;
}

export interface FleetExecutiveSummary {
  total_agents: number;
  online_agents: number;
  offline_agents: number;
  overdue_agents: number;
  reboot_needed_agents: number;
  maintenance_agents: number;
  availability_percent: number;
  patch_compliance_percent: number;
  fleet_health_score: number;
  active_alerts: {
    total: number;
    error: number;
    warning: number;
  };
  failing_checks_count: number;
  agents_with_pending_patches: number;
  ad_joined_agents?: number;
  outside_ad_agents?: number;
  outside_ad_agent_ids?: string[];
  ad_joined_agent_ids?: string[];
  domain_map?: Record<string, { part_of_domain: boolean; domain: string }>;
  timestamp: string;
}

let _execSummaryCache: FleetExecutiveSummary | null = null;
let _execSummaryCacheAt = 0;
let _execSummaryInflight: Promise<FleetExecutiveSummary> | null = null;
const EXEC_SUMMARY_TTL_MS = 10_000;

export async function fetchFleetExecutiveSummary(
  force = false,
): Promise<FleetExecutiveSummary> {
  const now = Date.now();
  if (!force && _execSummaryCache && now - _execSummaryCacheAt < EXEC_SUMMARY_TTL_MS) {
    return _execSummaryCache;
  }
  if (!force && _execSummaryInflight) {
    return _execSummaryInflight;
  }

  const req = axios
    .get("/agents/executive-summary/", {
      params: force ? { force: 1 } : undefined,
    })
    .then(({ data }) => {
      if (data?.domain_map) {
        fleetDomainMap.value = data.domain_map;
      }
      if (Array.isArray(data?.outside_ad_agent_ids)) {
        fleetOutsideAdIds.value = data.outside_ad_agent_ids;
      }
      if (Array.isArray(data?.ad_joined_agent_ids)) {
        fleetInsideAdIds.value = data.ad_joined_agent_ids;
      }
      _execSummaryCache = data;
      _execSummaryCacheAt = Date.now();
      return data;
    })
    .finally(() => {
      if (_execSummaryInflight === req) {
        _execSummaryInflight = null;
      }
    });

  _execSummaryInflight = req;
  return req;
}

export async function fetchAgentLiveTelemetry(agentId: string): Promise<LiveTelemetrySnapshot> {
  const { data } = await axios.get(`/agents/${agentId}/telemetry/`);
  return data;
}

export async function fetchAgentSecurityAudit(agentId: string): Promise<SecurityAuditReport> {
  const { data } = await axios.get(`/agents/${agentId}/security-audit/`);
  return data;
}

export async function queryAgentSecurityDetails(
  agentId: string,
  queryType: "startup_items" | "local_users" | "bitlocker_status",
) {
  const { data } = await axios.post(`/agents/${agentId}/security-audit/`, {
    query_type: queryType,
  });
  return data;
}

export async function fetchAgentFirewallStatus(agentId: string) {
  const { data } = await axios.get(`/agents/${agentId}/firewall/`);
  return data;
}

export async function executeAgentFirewallRule(
  agentId: string,
  payload: {
    action: "enable_all" | "disable_all" | "block_port" | "allow_port" | "delete_rule";
    rule_name?: string;
    direction?: "in" | "out";
    protocol?: "TCP" | "UDP";
    port?: string;
    remote_ip?: string;
  },
) {
  const { data } = await axios.post(`/agents/${agentId}/firewall/`, payload);
  return data;
}

export async function fetchAgentNetConnections(agentId: string): Promise<NetConnectionInfo[]> {
  const { data } = await axios.get(`/agents/${agentId}/network/`);
  return data;
}

export async function runAgentPortScan(
  agentId: string,
  host: string,
  ports = "",
  timeoutMs = 600,
): Promise<PortScanResult> {
  const { data } = await axios.post(`/agents/${agentId}/network/`, {
    tool: "portscan",
    host,
    ports,
    timeout_ms: timeoutMs,
  });
  return data;
}

export async function runAgentNetDiag(
  agentId: string,
  target = "1.1.1.1",
): Promise<NetDiagReport> {
  const { data } = await axios.post(`/agents/${agentId}/network/`, {
    tool: "netdiag",
    target,
  });
  return data;
}

export async function triggerAgentSelfHeal(
  agentId: string,
  action: "self_heal" | "disk_cleanup" | "trim_memory" | "reset_network" = "self_heal",
  mode: "full" | "disk" | "services" | "network" | "winupdate" | "memory" = "full",
  fullReset = false,
) {
  const { data } = await axios.post(`/agents/${agentId}/self-heal/`, {
    action,
    mode,
    full_reset: fullReset,
  });
  return data;
}

export async function fetchAgentWingetPackages(agentId: string) {
  const { data } = await axios.get(`/agents/${agentId}/winget/`);
  return data;
}

export async function runAgentWingetOperation(
  agentId: string,
  operation: "install" | "upgrade",
  packageId = "all",
) {
  const { data } = await axios.post(`/agents/${agentId}/winget/`, {
    operation,
    package_id: packageId,
  });
  return data;
}

export async function runAgentAIDiagnostics(agentId: string) {
  const { data } = await axios.post(`/agents/${agentId}/ai-diagnostics/`);
  return data;
}

export interface HALinkHealthReport {
  agent_id: string;
  hostname: string;
  platform: string;
  agent_version?: string;
  api_reachable: boolean;
  api_latency_ms: number;
  nats_reachable: boolean;
  nats_latency_ms: number;
  nats_transport?: string;
  mesh_service_status: string;
  mesh_healthy: boolean;
  mesh_binary_exists?: boolean;
  mesh_process_count?: number;
  mesh_node_id?: string;
  mesh_id_synced?: boolean;
  proxy_configured: boolean;
  proxy_url: string;
  overall_status: "HEALTHY" | "DEGRADED" | "CRITICAL";
  recommendations: string[];
  timestamp: string;
}

export interface RDPSessionInfo {
  session_name: string;
  username: string;
  id: string;
  state: string;
}

export interface CorporateRDPStatus {
  hostname?: string;
  public_ip?: string;
  platform: string;
  rdp_enabled: boolean;
  nla_enabled: boolean;
  service_status: string;
  listening_port: number;
  port_reachable: boolean;
  local_ips: string[];
  active_sessions: RDPSessionInfo[];
  timestamp: string;
}

export async function fetchAgentHALinkHealth(agentId: string): Promise<HALinkHealthReport> {
  const { data } = await axios.get(`/agents/${agentId}/ha-link/`);
  return data;
}

export async function repairAgentHALink(agentId: string) {
  const { data } = await axios.post(`/agents/${agentId}/ha-link/`);
  return data;
}

export async function fetchAgentRDPStatus(agentId: string): Promise<CorporateRDPStatus> {
  const { data } = await axios.get(`/agents/${agentId}/rdp/`);
  return data;
}

export async function manageAgentRDP(
  agentId: string,
  action: "enable_rdp" | "disable_rdp" | "restart_rdp" | "logoff_session" | { action: string },
  enforceNLA = true,
  sessionId = "",
) {
  const normalizedAction = typeof action === "object" && action !== null ? action.action : action;
  const { data } = await axios.post(`/agents/${agentId}/rdp/`, {
    action: normalizedAction,
    enforce_nla: enforceNLA,
    session_id: sessionId,
  });
  return data;
}

export function resolveFirstReachableHost(
  rawIps?: string | null,
  hostname?: string | null,
  publicIp?: string | null,
): string {
  const candidates = String(rawIps || "")
    .split(",")
    .map((s) => s.split("/")[0].trim())
    .filter((ip) => ip && !ip.startsWith("127.") && ip !== "::1");
  return candidates[0] || String(hostname || "").trim() || String(publicIp || "").trim();
}

export function downloadNativeRDPFile(hostname: string, hostAddress: string, port = 3389) {
  const rdpContent = [
    `full address:s:${hostAddress}:${port}`,
    "prompt for credentials:i:1",
    "administrative session:i:1",
    "screen mode id:i:2",
    "use multimon:i:0",
    "desktopwidth:i:1920",
    "desktopheight:i:1080",
    "session bpp:i:32",
    "compression:i:1",
    "keyboardhook:i:2",
    "audiocapturemode:i:0",
    "videoplaybackmode:i:1",
    "connection type:i:7",
    "networkautodetect:i:1",
    "bandwidthautodetect:i:1",
    "enableworkspacereconnect:i:1",
    "enablecredsspsupport:i:1",
    "authentication level:i:2",
    "autoreconnection enabled:i:1",
  ].join("\r\n");

  const blob = new Blob([rdpContent], { type: "application/x-rdp;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${hostname || hostAddress}.rdp`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export interface HardwareDomainInventory {
  hostname: string;
  platform: string;
  manufacturer: string;
  model: string;
  serial_number: string;
  bios_version: string;
  domain_or_workgroup: string;
  part_of_domain: boolean;
  entra_id_joined: boolean;
  active_power_plan: string;
  gpus: string[];
  battery_present: boolean;
  battery_charge_pct: number;
  battery_status: string;
  printers_count: number;
  restore_points_count: number;
  timestamp: string;
}

export interface PrinterInfo {
  name: string;
  driver_name: string;
  port_name: string;
  printer_status: string;
  shared: boolean;
  job_count: number;
}

export interface RestorePointInfo {
  sequence_number: number;
  description: string;
  creation_time: string;
  event_type: string;
}

export async function fetchAgentHardwareInventory(
  agentId: string,
): Promise<HardwareDomainInventory> {
  const { data } = await axios.get(`/agents/${agentId}/hardware-inventory/`);
  return data;
}

export async function runAgentAdminAction(
  agentId: string,
  action: "gpupdate_force" | "high_performance_power" | "sync_time" | "clear_print_spooler",
) {
  const { data } = await axios.post(`/agents/${agentId}/hardware-inventory/`, {
    action,
  });
  return data;
}

export async function fetchAgentPrinters(agentId: string): Promise<PrinterInfo[]> {
  const { data } = await axios.get(`/agents/${agentId}/printers/`);
  return data;
}

export async function runAgentPrinterAction(
  agentId: string,
  action: "clear_queue" | "set_default" | "test_page",
  printerName: string,
) {
  const { data } = await axios.post(`/agents/${agentId}/printers/`, {
    action,
    printer_name: printerName,
  });
  return data;
}

export async function fetchAgentRestorePoints(
  agentId: string,
): Promise<{ restore_points: RestorePointInfo[] }> {
  const { data } = await axios.get(`/agents/${agentId}/it-support/`);
  return data;
}

export async function createAgentRestorePoint(agentId: string, description: string) {
  const { data } = await axios.post(`/agents/${agentId}/it-support/`, {
    tool_type: "system_restore",
    description,
  });
  return data;
}

export async function sendAgentITSupportMessage(
  agentId: string,
  title: string,
  message: string,
  timeoutSec = 60,
) {
  const { data } = await axios.post(`/agents/${agentId}/it-support/`, {
    tool_type: "broadcast_msg",
    title,
    message,
    timeout_sec: timeoutSec,
  });
  return data;
}

export interface WindowsServerADProfile {
  hostname: string;
  platform: string;
  os_caption: string;
  os_version: string;
  environment_mode: "active_directory" | "workgroup_standalone" | "linux_standalone";
  is_windows_server: boolean;
  is_domain_controller: boolean;
  part_of_domain: boolean;
  domain_name: string;
  workgroup_name: string;
  forest_name: string;
  domain_role_id: number;
  domain_role_label: string;
  domain_controller_name: string;
  domain_controller_address: string;
  ad_site_name: string;
  computer_dn: string;
  organizational_unit: string;
  secure_channel_valid: boolean;
  sysvol_reachable: boolean;
  netlogon_reachable: boolean;
  time_sync_source: string;
  deployed_via_gpo: boolean;
  deployment_mode: string;
  last_gpo_verify: string;
  applied_computer_gpos: string[];
  installed_server_roles: string[];
  ad_critical_services: Record<string, string>;
  recommended_agent_type: string;
  client_id?: number;
  client_name?: string;
  site_id?: number;
  site_name?: string;
  timestamp: string;
}

export async function fetchAgentADServerStatus(
  agentId: string,
): Promise<WindowsServerADProfile> {
  const { data } = await axios.get(`/agents/${agentId}/ad-server/`);
  return data;
}

export async function runAgentADServerAction(
  agentId: string,
  action:
    | "test_secure_channel"
    | "repair_secure_channel"
    | "gpupdate_registerdns"
    | "sync_standalone_ntp"
    | "dcdiag_server_health"
    | "generate_deploy_info",
) {
  const { data } = await axios.post(`/agents/${agentId}/ad-server/`, {
    action,
  });
  return data;
}

export interface FleetADAuditAgentItem {
  agent_id: string;
  hostname: string;
  client_name: string;
  site_name: string;
  monitoring_type: string;
  operating_system: string;
  logged_in_username: string;
  local_ips: string;
  part_of_domain: boolean;
  domain_or_workgroup: string;
  domain_name: string;
  workgroup_name: string;
  status: string;
}

export interface FleetOutsideADAuditReport {
  total_agents: number;
  outside_ad_count: number;
  inside_ad_count: number;
  detected_domains: string[];
  outside_ad_agents: FleetADAuditAgentItem[];
  inside_ad_agents: FleetADAuditAgentItem[];
  timestamp: string;
}

export async function fetchFleetOutsideADAudit(
  agentId: string,
): Promise<FleetOutsideADAuditReport> {
  const { data } = await axios.post(`/agents/${agentId}/ad-server/`, {
    action: "fleet_outside_ad_audit",
  });
  return data;
}

export async function joinAgentToADDomain(
  agentId: string,
  payload: {
    target_agent_id?: string;
    domain: string;
    username: string;
    password: string;
    ou_path?: string;
    dns_server?: string;
    new_hostname?: string;
    restart?: boolean;
  },
) {
  const { data } = await axios.post(`/agents/${agentId}/ad-server/`, {
    action: "join_ad_domain",
    ...payload,
  });
  return data;
}

export interface DiscoveredLANHost {
  ip_address: string;
  hostname: string;
  mac_address: string;
  discovery_source: string[];
  open_services: string[];
  estimated_type: string;
  smb_user: string;
  reachable: boolean;
  registered_in_rmm?: boolean;
  rmm_agent_id?: string;
  rmm_hostname?: string;
}

export interface UnitLANDiscoveryReport {
  server_hostname: string;
  server_platform: string;
  local_subnets: string[];
  total_found: number;
  computers_count: number;
  registered_count?: number;
  unregistered_count?: number;
  client_name?: string;
  site_name?: string;
  hosts: DiscoveredLANHost[];
  duration_ms: number;
  timestamp: string;
}

export async function runAgentLANDiscovery(
  agentId: string,
  subnet = "",
): Promise<UnitLANDiscoveryReport> {
  const { data } = await axios.post(`/agents/${agentId}/lan-discovery/`, {
    subnet,
  });
  return data;
}

export interface FleetSyncResult {
  status: string;
  total: number;
  online: number;
  offline: number;
  overdue: number;
  reboot_needed: number;
  recovered_count: number;
  recovered_hostnames: string[];
  demoted_count?: number;
  demoted_hostnames?: string[];
  deduplicated_count: number;
  deduplicated_hostnames: string[];
  timestamp: string;
}

export async function syncAndCleanupFleet(payload?: {
  deduplicate?: boolean;
  wake_overdue?: boolean;
}): Promise<FleetSyncResult> {
  const { data } = await axios.post("/agents/fleet-sync/", payload || {});
  return data;
}

export interface FleetBulkCLIResultItem {
  agent_id: string;
  hostname: string;
  client: string;
  site: string;
  plat: string;
  success: boolean;
  output: string;
}

export interface FleetBulkCLIResponse {
  status: string;
  total_targeted: number;
  success_count: number;
  failed_count: number;
  results: FleetBulkCLIResultItem[];
  timestamp: string;
}

export async function runFleetBulkCLI(payload: {
  target?: string;
  preset?: string;
  shell?: string;
  command?: string;
  timeout?: number;
  agent_ids?: string[];
  only_online?: boolean;
}): Promise<FleetBulkCLIResponse> {
  const { data } = await axios.post("/agents/fleet-bulk-cli/", payload);
  return data;
}

export type MeshPauseAction = "pause_mesh_temp" | "pause_mesh_permanent" | "resume_mesh";

export interface MeshPauseRecord {
  mode: "temporary" | "permanent" | string;
  note: string;
  updated_at?: string;
  updated_by?: string;
  service_status?: string;
  start_mode?: string;
}

export interface MeshPauseControlResponse {
  message: string;
  mode: string;
  service_status?: string;
  start_mode?: string;
  processes?: number | null;
  record?: MeshPauseRecord | null;
}

export interface MeshCategoryNoteResponse {
  note: string;
  updated_at: string;
  updated_by: string;
}

export async function controlAgentMeshPause(
  agentId: string,
  action: MeshPauseAction,
  keepalive = false,
  note?: string,
): Promise<MeshPauseControlResponse> {
  const payload: Record<string, unknown> = {
    action,
    fire_and_forget: keepalive,
  };
  if (typeof note === "string") {
    payload.note = note;
  }

  if (keepalive && typeof fetch !== "undefined") {
    const token = useAuthStore().token;
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (token) headers.Authorization = `Token ${token}`;
    await fetch(`${getBaseUrl()}/agents/${agentId}/meshcentral/`, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
      keepalive: true,
      credentials: "include",
    });
    return {
      message: action === "pause_mesh_permanent" ? "Pausa Permanente de Mesh ativada" : "Modo Banco ativado",
      mode: action === "pause_mesh_permanent" ? "permanent" : action === "resume_mesh" ? "active" : "temporary",
    };
  }

  const { data } = await axios.post(`/agents/${agentId}/meshcentral/`, payload);
  if (typeof data === "string") {
    return { message: data, mode: action };
  }
  return {
    message: data?.message || "Ação no Mesh Agent concluída com sucesso.",
    mode: data?.mode || action,
    service_status: data?.service_status,
    start_mode: data?.start_mode,
    processes: data?.processes,
    record: data?.record || null,
  };
}

export async function updateAgentMeshPauseNote(
  agentId: string,
  note: string,
  mode?: "temporary" | "permanent",
): Promise<{ message: string; mode: string; record: MeshPauseRecord }> {
  const { data } = await axios.post(`/agents/${agentId}/meshcentral/`, {
    action: "update_mesh_note",
    note,
    ...(mode ? { mode } : {}),
  });
  return {
    message: data?.message || "Nota atualizada com sucesso.",
    mode: data?.mode || mode || "permanent",
    record: data?.record || { mode: mode || "permanent", note },
  };
}

export async function fetchMeshCategoryNote(): Promise<MeshCategoryNoteResponse> {
  const { data } = await axios.get("/agents/mesh-pause-note/");
  return {
    note: data?.note || "",
    updated_at: data?.updated_at || "",
    updated_by: data?.updated_by || "",
  };
}

export async function saveMeshCategoryNote(note: string): Promise<MeshCategoryNoteResponse> {
  const { data } = await axios.post("/agents/mesh-pause-note/", { note });
  return {
    note: data?.note || "",
    updated_at: data?.updated_at || "",
    updated_by: data?.updated_by || "",
  };
}

export interface SupportOverlayMessage {
  id: number;
  sender: "tech" | "user";
  author: string;
  text: string;
  ts: string;
  ts_iso?: string;
}

export interface SupportOverlaySession {
  session_id: string;
  agent_id?: string;
  hostname?: string;
  brand_name?: string;
  org_name?: string;
  technician?: string;
  mode?: "auto" | "manual";
  suppressed?: boolean;
  chat_open_seq?: number;
  status: "active" | "standby" | "idle" | "closed" | "disconnected_by_user" | "unsupported";
  started_at?: string;
  dispatched?: boolean;
  auto_launched?: boolean;
  close_reason?: string;
  desktop_connected?: boolean;
  mesh_desktop_authoritative?: boolean;
  message?: string;
  messages: SupportOverlayMessage[];
}

export async function launchSupportOverlay(
  agentId: string,
  options?: { async?: boolean; brand_name?: string; org_name?: string; mode?: "auto" | "manual"; session_id?: string; force_relaunch?: boolean },
): Promise<SupportOverlaySession> {
  const { data } = await axios.post(`/agents/${agentId}/support-overlay/`, {
    action: "launch",
    ...(options || {}),
  });
  return {
    session_id: data?.session_id || "",
    status: data?.status || "active",
    brand_name: data?.brand_name || "Suporte CRD",
    org_name: data?.org_name || "TI CRD MEDICINA DIAGNÓSTICA",
    technician: data?.technician || "",
    mode: data?.mode || "manual",
    suppressed: Boolean(data?.suppressed),
    chat_open_seq: Number(data?.chat_open_seq || 0),
    dispatched: Boolean(data?.dispatched),
    message: data?.message || "",
    messages: Array.isArray(data?.messages) ? data.messages : [],
  };
}

export async function hideSupportOverlay(
  agentId: string,
  sessionId = "",
): Promise<{ status: string; message?: string }> {
  const { data } = await axios.post(`/agents/${agentId}/support-overlay/`, {
    action: "hide",
    session_id: sessionId,
  });
  return {
    status: data?.status || "standby",
    message: data?.message || "Atalho Suporte CRD ocultado.",
  };
}

export async function syncSupportOverlay(
  agentId: string,
  sessionId = "",
  since = 0,
  options?: { auto_launch?: boolean; auto_close?: boolean },
): Promise<SupportOverlaySession> {
  const { data } = await axios.post(`/agents/${agentId}/support-overlay/`, {
    action: "sync",
    session_id: sessionId,
    since,
    auto_launch: options?.auto_launch ?? true,
    auto_close: options?.auto_close ?? true,
  });
  return {
    session_id: data?.session_id || "",
    status: data?.status || "idle",
    brand_name: data?.brand_name || "Suporte CRD",
    org_name: data?.org_name || "TI CRD MEDICINA DIAGNÓSTICA",
    technician: data?.technician || "",
    mode: data?.mode,
    suppressed: Boolean(data?.suppressed),
    chat_open_seq: Number(data?.chat_open_seq || 0),
    dispatched: Boolean(data?.dispatched),
    auto_launched: Boolean(data?.auto_launched),
    close_reason: data?.close_reason || "",
    desktop_connected: Boolean(data?.desktop_connected),
    mesh_desktop_authoritative: Boolean(data?.mesh_desktop_authoritative),
    messages: Array.isArray(data?.messages) ? data.messages : [],
  };
}

export async function heartbeatSupportOverlay(
  agentId: string,
  sessionId: string,
  since = 0,
): Promise<SupportOverlaySession> {
  const { data } = await axios.post(`/agents/${agentId}/support-overlay/`, {
    action: "heartbeat",
    session_id: sessionId,
    since,
  });
  return {
    session_id: data?.session_id || sessionId,
    status: data?.status || "closed",
    brand_name: data?.brand_name || "Suporte CRD",
    org_name: data?.org_name || "TI CRD MEDICINA DIAGNÓSTICA",
    technician: data?.technician || "",
    messages: Array.isArray(data?.messages) ? data.messages : [],
  };
}

export async function sendSupportOverlayChat(
  agentId: string,
  sessionId: string,
  text: string,
): Promise<{ status: string; message?: SupportOverlayMessage }> {
  const { data } = await axios.post(`/agents/${agentId}/support-overlay/`, {
    action: "send_message",
    session_id: sessionId,
    text,
  });
  return {
    status: data?.status || "active",
    message: data?.message,
  };
}

export async function closeSupportOverlay(
  agentId: string,
  sessionId: string,
  keepalive = false,
): Promise<{ status: string; message?: string }> {
  const payload = {
    action: "close",
    session_id: sessionId,
    force_kill: true,
  };
  if (keepalive && typeof fetch !== "undefined") {
    const token = useAuthStore().token;
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (token) headers.Authorization = `Token ${token}`;
    await fetch(`${getBaseUrl()}/agents/${agentId}/support-overlay/`, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
      keepalive: true,
      credentials: "include",
    });
    return { status: "closed" };
  }
  const { data } = await axios.post(`/agents/${agentId}/support-overlay/`, payload);
  return {
    status: data?.status || "closed",
    message: data?.message || "Atalho Suporte CRD fechado.",
  };
}

export async function pauseAgentMeshForBanking(
  agentId: string,
  keepalive = false,
  permanent = false,
): Promise<string> {
  const res = await controlAgentMeshPause(
    agentId,
    permanent ? "pause_mesh_permanent" : "pause_mesh_temp",
    keepalive,
  );
  return res.message;
}

export interface XPInstallerStatus {
  binary_ready: boolean;
  binary_size_bytes: number;
  version: string;
}

export async function fetchXPInstallerStatus(): Promise<XPInstallerStatus> {
  const { data } = await axios.get("/agents/xp-installer/");
  return {
    binary_ready: Boolean(data?.binary_ready),
    binary_size_bytes: Number(data?.binary_size_bytes || 0),
    version: String(data?.version || "1.0.0"),
  };
}

export async function downloadXPInstallerZip(payload: {
  site: number;
  monitoring_type: "workstation" | "server";
  description?: string;
}): Promise<string> {
  const resp = await axios.post("/agents/xp-installer/", payload, {
    responseType: "blob",
  });
  const cd = String(resp.headers?.["content-disposition"] || "");
  const m = cd.match(/filename="?([^";]+)"?/i);
  const filename = m ? m[1] : "SuporteCRD-XP.zip";
  const blob = new Blob([resp.data], { type: "application/zip" });
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => window.URL.revokeObjectURL(url), 1500);
  return filename;
}

export interface XPRemoteEvent {
  type: "move" | "mousedown" | "mouseup" | "click" | "dblclick" | "wheel" | "keydown" | "keyup" | "combo" | "text" | "special";
  x?: number;
  y?: number;
  button?: "left" | "right" | "middle";
  delta_y?: number;
  vk?: number;
  ctrl?: boolean;
  shift?: boolean;
  alt?: boolean;
  meta?: boolean;
  text?: string;
  special?:
    | "win"
    | "win_r"
    | "win_e"
    | "win_d"
    | "win_x"
    | "win_l"
    | "alt_tab"
    | "alt_f4"
    | "taskmgr"
    | "ctrl_shift_esc"
    | "ctrl_esc"
    | "release_modifiers";
}

export async function xpRemoteAction(
  agentId: string,
  payload: Record<string, unknown>,
  keepalive = false,
): Promise<Record<string, unknown>> {
  if (keepalive && typeof fetch !== "undefined") {
    const token = useAuthStore().token;
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (token) headers.Authorization = `Token ${token}`;
    await fetch(`${getBaseUrl()}/agents/${agentId}/xp-remote/`, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
      keepalive: true,
      credentials: "include",
    });
    return { status: "ok" };
  }
  const { data } = await axios.post(`/agents/${agentId}/xp-remote/`, payload);
  return data || {};
}

export async function fetchXPRemoteFrame(
  agentId: string,
  sinceSeq = 0,
): Promise<{ status: number; blob: Blob | null; seq: number; width: number; height: number }> {
  const resp = await axios.get(`/agents/${agentId}/xp-remote/frame/`, {
    params: { since: sinceSeq },
    responseType: "blob",
    validateStatus: (s) => s === 200 || s === 204,
  });
  if (resp.status === 204 || !resp.data) {
    return { status: 204, blob: null, seq: sinceSeq, width: 0, height: 0 };
  }
  return {
    status: 200,
    blob: resp.data as Blob,
    seq: Number(resp.headers?.["x-frame-seq"] || sinceSeq + 1),
    width: Number(resp.headers?.["x-screen-width"] || 1024),
    height: Number(resp.headers?.["x-screen-height"] || 768),
  };
}

export interface ADDirectoryComputer {
  name: string;
  dns_hostname: string;
  distinguished_name: string;
  folder_group: string;
  folder_path: string;
  is_root_domain: boolean;
  is_default_container: boolean;
  enabled: boolean;
  is_dc: boolean;
  operating_system: string;
  os_version: string;
  description: string;
  last_logon: string;
  days_since_logon: number | null;
  in_tactical: boolean;
  sync_state: "online" | "offline" | "overdue" | "missing";
  agent_id: string | null;
  tactical_hostname: string | null;
  tactical_client: string | null;
  tactical_site: string | null;
  tactical_site_id: number | null;
  tactical_version: string | null;
  tactical_last_seen: string | null;
}

export interface ADDirectoryFolderSummary {
  folder: string;
  total: number;
  enabled: number;
  in_tactical: number;
  online: number;
  offline_or_overdue: number;
  missing: number;
  missing_enabled: number;
  missing_active_90d: number;
  is_default_container: boolean;
  is_root_domain: boolean;
}

export interface ADDirectoryProbeInfo {
  agent_id: string;
  hostname: string;
  client: string;
  site: string;
  monitoring_type?: string;
  domain?: string;
  is_dc?: boolean;
  part_of_domain?: boolean;
}

export interface ADDirectoryAuditReport {
  ok: boolean;
  error?: string;
  domain: string;
  netbios: string;
  default_nc: string;
  probe_agent: ADDirectoryProbeInfo;
  available_probes: ADDirectoryProbeInfo[];
  summary: {
    total_ad: number;
    enabled_ad: number;
    disabled_ad: number;
    present_in_tactical: number;
    online_in_tactical: number;
    offline_in_tactical: number;
    missing_from_tactical: number;
    missing_enabled: number;
    missing_active_90d: number;
    default_container_missing: number;
    root_domain_missing: number;
  };
  folder_summary: ADDirectoryFolderSummary[];
  diagnostics: string[];
  computers: ADDirectoryComputer[];
  timestamp: string;
}

export interface ADPushInstallResultItem {
  hostname: string;
  ip: string;
  success: boolean;
  method: string;
  status: string;
  detail: string;
}

export interface ADPushInstallResponse {
  ok: boolean;
  probe_agent: string;
  client: string;
  site: string;
  total: number;
  succeeded: number;
  failed: number;
  results: ADPushInstallResultItem[];
}

export interface ADPublishGPOResponse {
  ok: boolean;
  mode?: string;
  filename?: string;
  script?: string;
  netlogon_path?: string;
  gpo_linked?: boolean;
  gpupdate_count?: number;
  message?: string;
}

const adRequestConfig = {
  skipGlobalErrorNotify: true,
} as const;

export async function fetchADDirectoryAudit(
  options?:
    | string
    | {
        probeAgentId?: string;
        ldapServer?: string;
        username?: string;
        password?: string;
      },
): Promise<ADDirectoryAuditReport> {
  if (!options || typeof options === "string") {
    const params = options ? { probe_agent_id: options } : undefined;
    const { data } = await axios.get("/agents/ad-directory-audit/", {
      ...adRequestConfig,
      params,
    });
    return data;
  }
  if (options.ldapServer || options.username || options.password) {
    const { data } = await axios.post(
      "/agents/ad-directory-audit/",
      {
        probe_agent_id: options.probeAgentId || undefined,
        ldap_server: options.ldapServer || undefined,
        username: options.username || undefined,
        password: options.password || undefined,
      },
      adRequestConfig,
    );
    return data;
  }
  const params = options.probeAgentId ? { probe_agent_id: options.probeAgentId } : undefined;
  const { data } = await axios.get("/agents/ad-directory-audit/", {
    ...adRequestConfig,
    params,
  });
  return data;
}

export async function publishADGPO(payload: {
  mode: "publish_from_probe" | "generate_dc_script";
  site_id: number;
  probe_agent_id?: string;
  agent_type?: "both" | "workstation" | "server";
  rdp?: number;
  ping?: number;
  power?: number;
  banking_mode?: boolean;
  auto_link_gpo?: boolean;
  run_gpupdate?: boolean;
  api?: string;
}): Promise<ADPublishGPOResponse> {
  const { data } = await axios.post(
    "/agents/ad-publish-gpo/",
    {
      api: payload.api || getBaseUrl(),
      ...payload,
    },
    adRequestConfig,
  );
  return data;
}

export async function pushInstallADComputers(payload: {
  hostnames: string[];
  site_id: number;
  probe_agent_id?: string;
  agent_type?: "both" | "workstation" | "server";
  rdp?: number;
  ping?: number;
  power?: number;
  banking_mode?: boolean;
  force_reinstall?: boolean;
  username?: string;
  password?: string;
  api?: string;
}): Promise<ADPushInstallResponse> {
  const { data } = await axios.post(
    "/agents/ad-push-install/",
    {
      api: payload.api || getBaseUrl(),
      ...payload,
    },
    adRequestConfig,
  );
  return data;
}

export type InventoryCategory =
  | "ativo_monitorado"
  | "monitor"
  | "celular_mobile"
  | "ativo_rede"
  | "passivo_rede"
  | "estacao_sem_agente"
  | "equipamento_medico"
  | "impressora_periferico"
  | "em_manutencao"
  | "emprestado";

export interface EquipmentLifecycleEvent {
  at: string;
  label: string;
  state: "em_operacao" | "manutencao" | "emprestado" | string;
  action: "start_maintenance" | "start_loan" | "return_operation" | string;
  actor: string;
  person_or_vendor: string;
  ticket: string;
  reason: string;
  expected_return: string;
}

export interface EquipmentLifecycleInfo {
  state: "em_operacao" | "manutencao" | "emprestado";
  state_label: string;
  vendor: string;
  ticket: string;
  borrower: string;
  borrower_contact: string;
  reason: string;
  started_at: string;
  started_at_br: string;
  expected_return: string;
  expected_return_br: string;
  days_elapsed: number | null;
  is_overdue: boolean;
  days_overdue: number;
  summary_label: string;
  updated_by: string;
  updated_at: string;
  history: EquipmentLifecycleEvent[];
}

export interface EquipmentHardwareSpecs {
  cpu_model: string[];
  total_ram_gb: number;
  graphics: string;
  physical_disks: string[];
  plat: string;
  goarch: string;
  version: string;
  boot_time: number | null;
  last_seen: string;
  needs_reboot: boolean;
  maintenance_mode: boolean;
  monitoring_type: string;
  description: string;
}

export interface MonitorDisplayInfo {
  asset_id?: number | null;
  patrimonio?: string;
  index?: number;
  manufacturer: string;
  model: string;
  serial_number?: string;
  inches?: number;
  size_label?: string;
  physical_dims?: string;
  connection?: string;
  resolution?: string;
  refresh_hz?: number;
  max_hz?: number;
  resolution_display?: string;
  year?: number;
  week?: number;
  is_internal?: boolean;
  is_tv?: boolean;
  panel_oem?: string;
  panel_code?: string;
  screen_kind?: string;
  short_label: string;
}

export interface LinkedPcInfo {
  agent_id: string | null;
  hostname: string;
  ip: string;
  patrimonio: string;
  sector: string;
  user: string;
  model: string;
  status: string;
  screen_index: number;
  total_screens: number;
}

export interface MobilePresenceEvent {
  at: string;
  label: string;
  state: string;
  event: string;
}

export interface MobilePresenceInfo {
  mobile_enrolled: boolean;
  presence_state: "na_unidade" | "fora_unidade" | "aguardando_vinculo";
  presence_label: string;
  presence_reason: string;
  minutes_since_seen: number | null;
  timeout_minutes: number;
  battery_percent: number | null;
  is_charging: boolean;
  storage_free_gb: number | null;
  storage_total_gb: number | null;
  wifi_ssid: string;
  network_type: string;
  gps_lat: number | null;
  gps_lng: number | null;
  distance_meters: number | null;
  imei: string;
  phone_number: string;
  agent_kind: string;
  last_seen_at: string;
  last_in_unit_at: string;
  last_left_unit_at: string;
  presence_history: MobilePresenceEvent[];
}

export interface InventorySiteOption {
  id: number;
  name: string;
  client_id: number;
  client_name: string;
  label: string;
}

export interface InventoryCategoryOption {
  value: InventoryCategory;
  label: string;
}

export interface InventoryAssetRow {
  row_key: string;
  asset_id: number | null;
  agent_id: string | null;
  has_agent: boolean;
  client_id: number;
  client_name: string;
  site_id: number;
  site_name: string;
  category: InventoryCategory;
  category_label: string;
  asset_subtype: string;
  patrimonio: string;
  name: string;
  ip_address: string;
  public_ip: string;
  mac_address: string;
  manufacturer: string;
  model_name: string;
  serial_number: string;
  operating_system: string;
  logged_in_username: string;
  sector_location: string;
  responsible: string;
  status: string;
  operational_status?: string;
  lifecycle?: EquipmentLifecycleInfo;
  hardware_specs?: EquipmentHardwareSpecs | null;
  linked_pc?: LinkedPcInfo | null;
  source: string;
  notes: string;
  monitors?: MonitorDisplayInfo[];
  monitor_count?: number;
  monitors_scanned_at?: string;
  extra_data?: Record<string, unknown>;
  mobile_presence?: MobilePresenceInfo | null;
  matched_agent_id: string | null;
  matched_agent_hostname: string;
  matched_agent_status: string;
  matched_agent_site: string;
  updated_at: string;
}

export interface InventorySummaryCounts {
  total: number;
  with_agent: number;
  agentless_total: number;
  monitores: number;
  celulares_mobile: number;
  celulares_na_unidade: number;
  celulares_fora_unidade: number;
  ativos_rede: number;
  passivos_rede: number;
  estacoes_sem_agente: number;
  equipamentos_medicos: number;
  impressoras_perifericos: number;
  em_manutencao: number;
  emprestados: number;
  atrasados: number;
  with_patrimonio: number;
  without_patrimonio: number;
  matched_with_agent: number;
}

export interface InventoryListResponse {
  sites: InventorySiteOption[];
  items: InventoryAssetRow[];
  summary: InventorySummaryCounts;
  categories: InventoryCategoryOption[];
  timestamp: string;
}

export interface InventoryImportRowInput {
  name: string;
  ip_address?: string;
  mac_address?: string;
  patrimonio?: string;
  manufacturer?: string;
  model_name?: string;
  serial_number?: string;
  operating_system?: string;
  sector_location?: string;
  responsible?: string;
  status?: string;
  notes?: string;
  category?: string;
  asset_subtype?: string;
}

export interface InventoryImportResponse {
  status: string;
  created: number;
  updated: number;
  skipped_agents: number;
  skipped_empty: number;
  site_name: string;
}

export async function fetchInventoryAssets(): Promise<InventoryListResponse> {
  const { data } = await axios.get("/agents/inventory-assets/", adRequestConfig);
  return data;
}

export async function saveInventoryAsset(payload: {
  asset_id?: number | null;
  agent_id?: string | null;
  site_id?: number;
  category?: InventoryCategory;
  asset_subtype?: string;
  patrimonio?: string;
  name?: string;
  ip_address?: string;
  mac_address?: string;
  manufacturer?: string;
  model_name?: string;
  serial_number?: string;
  operating_system?: string;
  sector_location?: string;
  responsible?: string;
  status?: string;
  notes?: string;
  imei?: string;
  phone_number?: string;
  unit_wifi_ssids?: string | string[];
  timeout_minutes?: number;
  lifecycle_vendor?: string;
  lifecycle_ticket?: string;
  lifecycle_borrower?: string;
  lifecycle_borrower_contact?: string;
  lifecycle_reason?: string;
  lifecycle_started_at?: string;
  lifecycle_expected_return?: string;
}): Promise<{ status: string; item: InventoryAssetRow }> {
  const { data } = await axios.post("/agents/inventory-assets/", payload, adRequestConfig);
  return data;
}

export async function updateEquipmentLifecycle(payload: {
  asset_id?: number | null;
  agent_id?: string | null;
  action: "start_maintenance" | "start_loan" | "return_operation";
  vendor?: string;
  ticket?: string;
  borrower?: string;
  borrower_contact?: string;
  reason?: string;
  started_at?: string;
  expected_return?: string;
  note?: string;
}): Promise<{ status: string; item: InventoryAssetRow; lifecycle: EquipmentLifecycleInfo }> {
  const { data } = await axios.post("/agents/inventory-assets/lifecycle/", payload, adRequestConfig);
  return data;
}

export async function scanFleetMonitors(payload: {
  site_id?: number | null;
  client_id?: number | null;
  agent_ids?: string[];
} = {}): Promise<{
  status: string;
  total_agents_eligible: number;
  scanned_ok: number;
  scanned_failed: number;
  total_displays_found: number;
  monitors_created: number;
  monitors_updated: number;
  monitors_moved: number;
  monitors_disconnected: number;
  duplicates_removed?: number;
}> {
  const { data } = await axios.post("/agents/inventory-assets/scan-monitors/", payload, {
    timeout: 180000,
  });
  return data;
}

export async function scanAgentMonitors(agentId: string): Promise<{
  status: string;
  agent_id: string;
  hostname: string;
  displays_found: number;
  created: number;
  updated: number;
  moved: number;
  disconnected: number;
  displays: MonitorDisplayInfo[];
}> {
  const { data } = await axios.post(`/agents/${agentId}/scan-monitors/`, {}, { timeout: 60000 });
  return data;
}

export async function autoFillInventorySectors(payload: {
  site_id?: number | null;
  client_id?: number | null;
} = {}): Promise<{
  status: string;
  updated_pcs: number;
  updated_monitors: number;
  skipped: number;
}> {
  const { data } = await axios.post("/agents/inventory-assets/auto-fill-sectors/", payload, adRequestConfig);
  return data;
}

export async function deduplicateInventoryAssets(payload: {
  site_id?: number | null;
  client_id?: number | null;
} = {}): Promise<{
  status: string;
  monitors_merged: number;
  mobiles_merged?: number;
  agentless_merged: number;
  total_removed: number;
}> {
  const { data } = await axios.post("/agents/inventory-assets/deduplicate/", payload, adRequestConfig);
  return data;
}

export async function fetchMobileInstallerStatus(): Promise<{
  apk_ready: boolean;
  apk_size_bytes: number;
  apk_url: string;
  api_url: string;
  web_url: string;
}> {
  const { data } = await axios.get("/agents/mobile-installer/", adRequestConfig);
  return data;
}

export async function createMobileEnrollToken(payload: {
  site_id: number;
  asset_id?: number | null;
  patrimonio?: string;
  device_label?: string;
  sector_location?: string;
  responsible?: string;
  phone_number?: string;
  imei?: string;
  unit_wifi_ssids?: string;
  timeout_minutes?: number;
}): Promise<{
  status: string;
  enroll_token: string;
  enroll_url: string;
  api_url: string;
  apk_ready: boolean;
  apk_url: string;
  site_label: string;
  expires_days: number;
}> {
  const { data } = await axios.post("/agents/mobile-installer/", payload, adRequestConfig);
  return data;
}

export async function scanFleetMobilePresence(siteId?: number | null): Promise<{
  status: string;
  checked: number;
  in_unit: number;
  outside_unit: number;
}> {
  const { data } = await axios.post(
    "/agents/inventory-assets/scan-mobile-presence/",
    siteId ? { site_id: siteId } : {},
    { timeout: 60000 },
  );
  return data;
}

export async function recordMobileMovement(
  assetId: number,
  payload: { action: "checkout" | "return"; responsible?: string; note?: string },
): Promise<{ status: string; presence: MobilePresenceInfo }> {
  const { data } = await axios.post(`/agents/inventory-assets/${assetId}/mobile-movement/`, payload, adRequestConfig);
  return data;
}

export async function deleteInventoryAsset(assetId: number): Promise<{ status: string }> {
  const { data } = await axios.delete(`/agents/inventory-assets/${assetId}/`, adRequestConfig);
  return data;
}

export async function importInventoryAssets(payload: {
  site_id: number;
  default_category: string;
  default_source?: string;
  replace_site_imports?: boolean;
  skip_matched_agents?: boolean;
  rows: InventoryImportRowInput[];
}): Promise<InventoryImportResponse> {
  const { data } = await axios.post("/agents/inventory-assets/import/", payload, adRequestConfig);
  return data;
}

export async function fetchAgentInventoryTag(agentId: string): Promise<InventoryAssetRow> {
  const { data } = await axios.get(`/agents/${agentId}/inventory-tag/`, adRequestConfig);
  return data;
}

export async function saveAgentInventoryTag(
  agentId: string,
  payload: {
    patrimonio?: string;
    sector_location?: string;
    responsible?: string;
    asset_subtype?: string;
    notes?: string;
  },
): Promise<InventoryAssetRow> {
  const { data } = await axios.post(`/agents/${agentId}/inventory-tag/`, payload, adRequestConfig);
  return data;
}

const ENTITY_BADGE_PALETTE = [
  "indigo-7",
  "teal-8",
  "blue-8",
  "cyan-9",
  "deep-purple-7",
  "blue-grey-8",
  "light-blue-9",
  "green-9",
];

export function getEntityBadgeColor(name?: string | null): string {
  const clean = String(name || "").trim().toLowerCase();
  if (!clean) return "blue-grey-7";
  let hash = 2166136261;
  for (let i = 0; i < clean.length; i += 1) {
    hash ^= clean.charCodeAt(i);
    hash = Math.imul(hash, 16777619) >>> 0;
  }
  return ENTITY_BADGE_PALETTE[hash % ENTITY_BADGE_PALETTE.length];
}

export interface FleetAccessShieldAutopilotStatus {
  enabled: boolean;
  ad_configured: boolean;
  ad_username: string;
  probe_agent_id: string;
  disable_sleep: boolean;
  force_unpause_mesh: boolean;
  updated_at: string;
  updated_by: string;
  shielded_count: number;
  last_run: string;
  last_summary: string;
  interval_minutes: number;
}

export interface FleetAccessShieldAgentRow {
  agent_id: string;
  hostname: string;
  client: string;
  site: string;
  site_id: number;
  plat: string;
  monitoring_type: string;
  status: "online" | "offline" | "overdue" | string;
  last_seen: string | null;
  local_ip: string;
  logged_in_username: string;
  mesh_node_id: string;
  mesh_node_found: boolean;
  mesh_connected: boolean;
  mesh_pause_mode: string;
  shielded?: boolean;
  severity:
    | "critical_mesh_up"
    | "critical"
    | "warning_mesh_up"
    | "mesh_down"
    | "warning"
    | "banking_perm"
    | "healthy"
    | string;
  issue: string;
  needs_action: boolean;
}

export interface FleetAccessShieldCounts {
  total: number;
  online: number;
  offline: number;
  overdue: number;
  mesh_connected: number;
  mesh_disconnected_online: number;
  mesh_recoverable_overdue: number;
  mesh_paused_temp: number;
  mesh_paused_perm: number;
  healthy_both: number;
}

export interface FleetAccessShieldReport {
  mesh_reachable: boolean;
  counts: FleetAccessShieldCounts;
  autopilot?: FleetAccessShieldAutopilotStatus;
  agents: FleetAccessShieldAgentRow[];
  probe_agent: { agent_id: string; hostname: string } | null;
  available_probes: ADDirectoryProbeAgent[];
  domain_hint: string;
  timestamp: string;
}

export interface FleetAccessShieldResultItem {
  agent_id: string;
  hostname: string;
  ip: string;
  success: boolean;
  method: string;
  status: string;
  causes: string[];
  fixes: string[];
  mesh_node_id?: string;
  tac_after?: string;
  mesh_after?: string;
  detail: string;
}

export interface FleetAccessShieldRunResponse {
  mode: string;
  probe?: string;
  total?: number;
  succeeded?: number;
  autopilot?: FleetAccessShieldAutopilotStatus;
  results?: FleetAccessShieldResultItem[];
  message: string;
}

export async function fetchFleetAccessShield(): Promise<FleetAccessShieldReport> {
  const { data } = await axios.get("/agents/fleet-access-shield/", adRequestConfig);
  return data;
}

export async function runFleetAccessShield(payload: {
  mode:
    | "shield_online"
    | "recover_via_mesh"
    | "recover_via_ad"
    | "reload_nats_ha"
    | "save_autopilot"
    | "clear_autopilot";
  enabled?: boolean;
  agent_ids?: string[];
  hostnames?: string[];
  probe_agent_id?: string;
  username?: string;
  password?: string;
  force_unpause_mesh?: boolean;
  disable_sleep?: boolean;
}): Promise<FleetAccessShieldRunResponse> {
  const { data } = await axios.post("/agents/fleet-access-shield/", payload, adRequestConfig);
  return data;
}



