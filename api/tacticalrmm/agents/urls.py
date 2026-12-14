from django.urls import path

from autotasks.views import GetAddAutoTasks
from checks.views import GetAddChecks
from logs.views import PendingActions

from . import (
    access_shield,
    views,
    views_enhanced,
    views_inventory_ext,
    views_support_overlay,
    views_xp_agent,
)

urlpatterns = [
    # enhanced REA / RMM Pro views
    path(
        "executive-summary/",
        views_enhanced.FleetExecutiveSummaryView.as_view(),
        name="fleet_executive_summary",
    ),
    path(
        "fleet-sync/",
        views_enhanced.FleetSyncAndCleanupView.as_view(),
        name="fleet_sync_cleanup",
    ),
    path(
        "fleet-access-shield/",
        access_shield.FleetAccessShieldView.as_view(),
        name="fleet_access_shield",
    ),
    path(
        "fleet-bulk-cli/",
        views_enhanced.FleetBulkCLIView.as_view(),
        name="fleet_bulk_cli",
    ),
    path(
        "ad-directory-audit/",
        views_enhanced.FleetADDirectoryAuditView.as_view(),
        name="fleet_ad_directory_audit",
    ),
    path(
        "ad-push-install/",
        views_enhanced.FleetADPushInstallView.as_view(),
        name="fleet_ad_push_install",
    ),
    path(
        "ad-publish-gpo/",
        views_enhanced.FleetADPublishGPOView.as_view(),
        name="fleet_ad_publish_gpo",
    ),
    path(
        "inventory-assets/",
        views_enhanced.FleetInventoryAssetsView.as_view(),
        name="fleet_inventory_assets",
    ),
    path(
        "inventory-assets/import/",
        views_enhanced.FleetInventoryAssetImportView.as_view(),
        name="fleet_inventory_assets_import",
    ),
    path(
        "inventory-assets/scan-monitors/",
        views_inventory_ext.FleetScanMonitorsView.as_view(),
        name="fleet_inventory_scan_monitors",
    ),
    path(
        "inventory-assets/auto-fill-sectors/",
        views_inventory_ext.FleetAutoFillSectorsView.as_view(),
        name="fleet_inventory_auto_fill_sectors",
    ),
    path(
        "inventory-assets/scan-mobile-presence/",
        views_inventory_ext.FleetScanMobilePresenceView.as_view(),
        name="fleet_inventory_scan_mobile_presence",
    ),
    path(
        "inventory-assets/lifecycle/",
        views_inventory_ext.EquipmentLifecycleActionView.as_view(),
        name="fleet_inventory_lifecycle",
    ),
    path(
        "inventory-assets/deduplicate/",
        views_inventory_ext.FleetDeduplicateInventoryView.as_view(),
        name="fleet_inventory_deduplicate",
    ),
    path(
        "inventory-assets/<int:pk>/mobile-movement/",
        views_inventory_ext.MobileMovementActionView.as_view(),
        name="fleet_inventory_mobile_movement",
    ),
    path(
        "inventory-assets/<int:pk>/",
        views_enhanced.FleetInventoryAssetDetailView.as_view(),
        name="fleet_inventory_asset_detail",
    ),
    path(
        "<agent:agent_id>/inventory-tag/",
        views_enhanced.AgentInventoryTagView.as_view(),
        name="agent_inventory_tag",
    ),
    path(
        "<agent:agent_id>/scan-monitors/",
        views_inventory_ext.AgentScanMonitorsView.as_view(),
        name="agent_scan_monitors",
    ),
    path(
        "mobile-installer/",
        views_inventory_ext.MobileInstallerView.as_view(),
        name="mobile_agent_installer",
    ),
    path(
        "mobile-agent/register/",
        views_inventory_ext.MobileAgentRegisterView.as_view(),
        name="mobile_agent_register",
    ),
    path(
        "mobile-agent/checkin/",
        views_inventory_ext.MobileAgentCheckinView.as_view(),
        name="mobile_agent_checkin",
    ),
    path(
        "<agent:agent_id>/telemetry/",
        views_enhanced.AgentLiveTelemetryView.as_view(),
        name="agent_live_telemetry",
    ),
    path(
        "<agent:agent_id>/security-audit/",
        views_enhanced.AgentSecurityAuditView.as_view(),
        name="agent_security_audit",
    ),
    path(
        "<agent:agent_id>/firewall/",
        views_enhanced.AgentFirewallManagerView.as_view(),
        name="agent_firewall_manager",
    ),
    path(
        "<agent:agent_id>/network/",
        views_enhanced.AgentNetworkToolsView.as_view(),
        name="agent_network_tools",
    ),
    path(
        "<agent:agent_id>/self-heal/",
        views_enhanced.AgentSelfHealingView.as_view(),
        name="agent_self_healing",
    ),
    path(
        "<agent:agent_id>/winget/",
        views_enhanced.AgentWingetManagerView.as_view(),
        name="agent_winget_manager",
    ),
    path(
        "<agent:agent_id>/ai-diagnostics/",
        views_enhanced.AgentAIDiagnosticsView.as_view(),
        name="agent_ai_diagnostics",
    ),
    path(
        "<agent:agent_id>/ha-link/",
        views_enhanced.AgentHALinkWatchdogView.as_view(),
        name="agent_ha_link_watchdog",
    ),
    path(
        "<agent:agent_id>/rdp/",
        views_enhanced.AgentRDPManagerView.as_view(),
        name="agent_rdp_manager",
    ),
    path(
        "<agent:agent_id>/hardware-inventory/",
        views_enhanced.AgentHardwareInventoryView.as_view(),
        name="agent_hardware_inventory",
    ),
    path(
        "<agent:agent_id>/printers/",
        views_enhanced.AgentPrintersManagerView.as_view(),
        name="agent_printers_manager",
    ),
    path(
        "<agent:agent_id>/it-support/",
        views_enhanced.AgentITSupportToolsView.as_view(),
        name="agent_it_support_tools",
    ),
    path(
        "<agent:agent_id>/ad-server/",
        views_enhanced.AgentADServerManagerView.as_view(),
        name="agent_ad_server_manager",
    ),
    path(
        "<agent:agent_id>/lan-discovery/",
        views_enhanced.AgentLANDiscoveryView.as_view(),
        name="agent_lan_discovery",
    ),
    # floating Suporte CRD remote overlay & live chat
    path(
        "support-overlay/client/<str:session_id>/",
        views_support_overlay.SupportOverlayClientView.as_view(),
        name="support_overlay_client",
    ),
    path(
        "<agent:agent_id>/support-overlay/",
        views_support_overlay.AgentSupportOverlayView.as_view(),
        name="agent_support_overlay",
    ),
    # agent views
    path("", views.GetAgents.as_view()),
    path("<agent:agent_id>/", views.GetUpdateDeleteAgent.as_view()),
    path("<agent:agent_id>/cmd/", views.send_raw_cmd),
    path("<agent:agent_id>/runscript/", views.run_script),
    path("<agent:agent_id>/wmi/", views.WMI.as_view()),
    path("<agent:agent_id>/recover/", views.recover),
    path("<agent:agent_id>/reboot/", views.Reboot.as_view()),
    path("<agent:agent_id>/shutdown/", views.Shutdown.as_view()),
    path("<agent:agent_id>/ping/", views.ping),
    # alias for checks get view
    path("<agent:agent_id>/checks/", GetAddChecks.as_view()),
    # alias for autotasks get view
    path("<agent:agent_id>/tasks/", GetAddAutoTasks.as_view()),
    # alias for pending actions get view
    path("<agent:agent_id>/pendingactions/", PendingActions.as_view()),
    # agent remote background
    path("<agent:agent_id>/meshcentral/", views.AgentMeshCentral.as_view()),
    path("<agent:agent_id>/<str:port>/webvnc/", views.WebVNC.as_view()),
    path("<agent:agent_id>/meshcentral/recover/", views.AgentMeshCentral.as_view()),
    path("<agent:agent_id>/processes/", views.AgentProcesses.as_view()),
    path("<agent:agent_id>/processes/<int:pid>/", views.AgentProcesses.as_view()),
    path("<agent:agent_id>/eventlog/<str:logtype>/<int:days>/", views.get_event_log),
    path("history/", views.AgentHistoryView.as_view()),  # TODO deprecated
    path(
        "<agent:agent_id>/history/", views.AgentHistoryView.as_view()
    ),  # TODO deprecated
    path("v2/history/", views.AgentHistoryViewV2.as_view()),
    path("v2/<agent:agent_id>/history/", views.AgentHistoryViewV2.as_view()),
    # agent notes
    path("notes/", views.GetAddNotes.as_view()),
    path("notes/<int:pk>/", views.GetEditDeleteNote.as_view()),
    path("<agent:agent_id>/notes/", views.GetAddNotes.as_view()),
    # bulk actions
    path("maintenance/bulk/", views.agent_maintenance),
    path("actions/bulk/", views.bulk),
    path("versions/", views.get_agent_versions),
    path("mesh-pause-note/", views.MeshPauseCategoryNoteView.as_view()),
    path("update/", views.update_agents),
    path("installer/", views.install_agent),
    path("bulkrecovery/", views.bulk_agent_recovery),
    path("scripthistory/", views.ScriptRunHistory.as_view()),
    path("<agent:agent_id>/wol/", views.wol),
    path("<agent:agent_id>/registry/", views.browse_registry, name="browse_registry"),
    path(
        "<agent:agent_id>/registry/create-key/",
        views.create_registry_key,
        name="create_registry_key",
    ),
    path(
        "<agent:agent_id>/registry/delete-key/",
        views.delete_registry_key,
        name="delete_registry_key",
    ),
    path(
        "<agent:agent_id>/registry/rename-key/",
        views.rename_registry_key,
        name="rename_registry_key",
    ),
    path(
        "<agent:agent_id>/registry/create-value/",
        views.create_registry_value,
        name="create_registry_value",
    ),
    path(
        "<agent:agent_id>/registry/delete-value/",
        views.delete_registry_value,
        name="delete_registry_value",
    ),
    path(
        "<agent:agent_id>/registry/rename-value/",
        views.rename_registry_value,
        name="rename_registry_value",
    ),
    path(
        "<agent:agent_id>/registry/modify-value/",
        views.modify_registry_value,
        name="modify_registry_value",
    ),
    path("<agent:agent_id>/terminal-defaults/", views.AgentTerminalDefaults.as_view()),
    path(
        "<agent:agent_id>/file-browser-defaults/",
        views.AgentFileBrowserDefaults.as_view(),
        name="file_browser_defaults",
    ),
    path(
        "<agent:agent_id>/files/",
        views.ListFiles.as_view(),
        name="list_files",
    ),
    path(
        "<agent:agent_id>/files/properties/",
        views.GetFileProperties.as_view(),
        name="get_file_properties",
    ),
    path(
        "<agent:agent_id>/files/exists/",
        views.CheckFileExists.as_view(),
        name="check_file_exists",
    ),
    path(
        "<agent:agent_id>/files/folder/",
        views.CreateFileFolder.as_view(),
        name="create_file_folder",
    ),
    path(
        "<agent:agent_id>/files/rename/",
        views.RenameFile.as_view(),
        name="rename_file",
    ),
    path(
        "<agent:agent_id>/files/transfers/",
        views.ListFileTransfers.as_view(),
        name="list_file_transfers",
    ),
    path(
        "<agent:agent_id>/files/upload/init/",
        views.InitFileUpload.as_view(),
        name="init_file_upload",
    ),
    path(
        "<agent:agent_id>/files/upload/<uuid:session_id>/chunk/",
        views.UploadFileChunk.as_view(),
        name="upload_file_chunk",
    ),
    path(
        "<agent:agent_id>/files/upload/<uuid:session_id>/complete/",
        views.CompleteFileUpload.as_view(),
        name="complete_file_upload",
    ),
    path(
        "<agent:agent_id>/files/upload/<uuid:session_id>/cancel/",
        views.CancelFileUpload.as_view(),
        name="cancel_file_upload",
    ),
    path(
        "<agent:agent_id>/files/download/init/",
        views.InitFileDownload.as_view(),
        name="init_file_download",
    ),
    path(
        "<agent:agent_id>/files/download/archive/init/",
        views.InitFileDownloadArchive.as_view(),
        name="init_file_download_archive",
    ),
    path(
        "<agent:agent_id>/files/download/<uuid:session_id>/chunk/",
        views.GetFileDownloadChunk.as_view(),
        name="get_file_download_chunk",
    ),
    path(
        "<agent:agent_id>/files/download/<uuid:session_id>/ack/",
        views.AckFileDownloadChunk.as_view(),
        name="ack_file_download_chunk",
    ),
    path(
        "<agent:agent_id>/files/download/<uuid:session_id>/complete/",
        views.CompleteFileDownload.as_view(),
        name="complete_file_download",
    ),
    path(
        "<agent:agent_id>/files/download/<uuid:session_id>/cancel/",
        views.CancelFileDownload.as_view(),
        name="cancel_file_download",
    ),
    path(
        "<agent:agent_id>/files/download/<uuid:session_id>/status/",
        views.GetFileDownloadStatus.as_view(),
        name="get_file_download_status",
    ),
    path(
        "<agent:agent_id>/files/extract/",
        views.InitFileExtract.as_view(),
        name="init_file_extract",
    ),
    path(
        "<agent:agent_id>/files/extract/<uuid:session_id>/",
        views.GetFileExtractStatus.as_view(),
        name="get_file_extract_status",
    ),
    path(
        "xp-installer/",
        views_xp_agent.XPInstallerView.as_view(),
        name="xp_agent_installer",
    ),
    path(
        "xp-agent/register/",
        views_xp_agent.XPAgentRegisterView.as_view(),
        name="xp_agent_register",
    ),
    path(
        "xp-agent/checkin/",
        views_xp_agent.XPAgentCheckinView.as_view(),
        name="xp_agent_checkin",
    ),
    path(
        "xp-agent/poll/<agent:agent_id>/",
        views_xp_agent.XPAgentPollView.as_view(),
        name="xp_agent_poll",
    ),
    path(
        "xp-agent/frame/<agent:agent_id>/",
        views_xp_agent.XPAgentFrameUploadView.as_view(),
        name="xp_agent_frame_upload",
    ),
    path(
        "xp-agent/input/<agent:agent_id>/",
        views_xp_agent.XPAgentInputPollView.as_view(),
        name="xp_agent_input_poll",
    ),
    path(
        "xp-agent/cmd-result/<agent:agent_id>/",
        views_xp_agent.XPAgentCmdResultView.as_view(),
        name="xp_agent_cmd_result",
    ),
    path(
        "<agent:agent_id>/xp-remote/",
        views_xp_agent.AgentXPRemoteControlView.as_view(),
        name="agent_xp_remote_control",
    ),
    path(
        "<agent:agent_id>/xp-remote/frame/",
        views_xp_agent.AgentXPRemoteFrameView.as_view(),
        name="agent_xp_remote_frame",
    ),
    path(
        "<agent:agent_id>/files/extract/<uuid:session_id>/cancel/",
        views.CancelFileExtract.as_view(),
        name="cancel_file_extract",
    ),
]
