package main

import (
	"bytes"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"io/ioutil"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"time"
)

const agentBuildVersion = "1.0.0"

type AgentConfig struct {
	APIURL         string `json:"api_url"`
	FallbackIP     string `json:"fallback_ip,omitempty"`
	InstallToken   string `json:"install_token,omitempty"`
	SiteID         int    `json:"site_id,omitempty"`
	MonitoringType string `json:"monitoring_type,omitempty"`
	Description    string `json:"description,omitempty"`
	AgentID        string `json:"agent_id,omitempty"`
	AgentToken     string `json:"agent_token,omitempty"`
}

type RegisterRequest struct {
	InstallToken   string          `json:"install_token"`
	SiteID         int             `json:"site_id"`
	MonitoringType string          `json:"monitoring_type"`
	Description    string          `json:"description"`
	Telemetry      SystemTelemetry `json:"telemetry"`
}

type RegisterResponse struct {
	AgentID    string `json:"agent_id"`
	AgentToken string `json:"agent_token"`
	Status     string `json:"status"`
	Detail     string `json:"detail"`
}

type PollCommand struct {
	ID      string `json:"id"`
	Command string `json:"command"`
}

type PollResponse struct {
	Status        string        `json:"status"`
	RemoteActive  bool          `json:"remote_active"`
	Technician    string        `json:"technician"`
	Quality       int           `json:"quality"`
	MaxWidth      int           `json:"max_width"`
	PendingCmds   []PollCommand `json:"commands"`
}

type InputBatchResponse struct {
	RemoteActive bool               `json:"remote_active"`
	Events       []RemoteInputEvent `json:"events"`
}

var (
	httpClient       *http.Client
	httpClientInsec  *http.Client
	useInsecureTLS   bool
	activeFallbackIP string
	useFallbackIP    bool
	logMu            sync.Mutex
	logFilePath      string
)

func buildDialer() func(network, addr string) (net.Conn, error) {
	baseDialer := &net.Dialer{Timeout: 8 * time.Second, KeepAlive: 30 * time.Second}
	return func(network, addr string) (net.Conn, error) {
		if useFallbackIP && activeFallbackIP != "" {
			_, port, err := net.SplitHostPort(addr)
			if err != nil || port == "" {
				port = "443"
			}
			return baseDialer.Dial(network, net.JoinHostPort(activeFallbackIP, port))
		}
		conn, err := baseDialer.Dial(network, addr)
		if err != nil && activeFallbackIP != "" {
			_, port, spErr := net.SplitHostPort(addr)
			if spErr != nil || port == "" {
				port = "443"
			}
			fbAddr := net.JoinHostPort(activeFallbackIP, port)
			if fbConn, fbErr := baseDialer.Dial(network, fbAddr); fbErr == nil {
				useFallbackIP = true
				logLine("DNS/rota direta falhou (" + err.Error() + "); usando rota LAN fallback " + fbAddr)
				return fbConn, nil
			}
		}
		return conn, err
	}
}

func initHTTPClients(fallbackIP string) {
	activeFallbackIP = strings.TrimSpace(fallbackIP)
	pool := x509.NewCertPool()
	pool.AppendCertsFromPEM([]byte(embeddedRootPEM))

	dialFn := buildDialer()
	strictTransport := &http.Transport{
		Dial: dialFn,
		TLSClientConfig: &tls.Config{
			RootCAs:    pool,
			MinVersion: tls.VersionTLS12,
		},
		MaxIdleConns:        10,
		IdleConnTimeout:     60 * time.Second,
		TLSHandshakeTimeout: 10 * time.Second,
	}
	insecTransport := &http.Transport{
		Dial: dialFn,
		TLSClientConfig: &tls.Config{
			InsecureSkipVerify: true,
			MinVersion:         tls.VersionTLS12,
		},
		MaxIdleConns:        10,
		IdleConnTimeout:     60 * time.Second,
		TLSHandshakeTimeout: 10 * time.Second,
	}
	httpClient = &http.Client{Transport: strictTransport, Timeout: 15 * time.Second}
	httpClientInsec = &http.Client{Transport: insecTransport, Timeout: 15 * time.Second}
}

func doHTTPRequest(req *http.Request) (*http.Response, error) {
	if useInsecureTLS {
		return httpClientInsec.Do(req)
	}
	resp, err := httpClient.Do(req)
	if err != nil {
		errLow := strings.ToLower(err.Error())
		if strings.Contains(errLow, "x509") || strings.Contains(errLow, "certificate") {
			logLine("TLS cert check fell back to pinned/insecure TLS 1.2 (XP clock or internal CA): " + err.Error())
			useInsecureTLS = true
			// Rebuild body if GetBody is present
			if req.GetBody != nil {
				if body, bErr := req.GetBody(); bErr == nil {
					req.Body = body
				}
			}
			return httpClientInsec.Do(req)
		}
	}
	return resp, err
}

func logLine(msg string) {
	logMu.Lock()
	defer logMu.Unlock()
	line := fmt.Sprintf("[%s] %s\r\n", time.Now().Format("2006-01-02 15:04:05"), msg)
	if logFilePath == "" {
		return
	}
	if fi, err := os.Stat(logFilePath); err == nil && fi.Size() > 512*1024 {
		os.Remove(logFilePath + ".old")
		os.Rename(logFilePath, logFilePath+".old")
	}
	f, err := os.OpenFile(logFilePath, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0644)
	if err == nil {
		f.WriteString(line)
		f.Close()
	}
}

func loadConfig(path string) (*AgentConfig, error) {
	raw, err := ioutil.ReadFile(path)
	if err != nil {
		return nil, err
	}
	// Strip UTF-8 BOM if present
	raw = bytes.TrimPrefix(raw, []byte{0xEF, 0xBB, 0xBF})
	var cfg AgentConfig
	if err := json.Unmarshal(raw, &cfg); err != nil {
		return nil, err
	}
	cfg.APIURL = strings.TrimRight(strings.TrimSpace(cfg.APIURL), "/")
	if cfg.MonitoringType == "" {
		cfg.MonitoringType = "workstation"
	}
	return &cfg, nil
}

func saveConfig(path string, cfg *AgentConfig) error {
	data, err := json.MarshalIndent(cfg, "", "  ")
	if err != nil {
		return err
	}
	return ioutil.WriteFile(path, data, 0600)
}

func postJSON(url string, token string, bodyObj interface{}, outObj interface{}) (int, error) {
	raw, err := json.Marshal(bodyObj)
	if err != nil {
		return 0, err
	}
	req, err := http.NewRequest("POST", url, bytes.NewReader(raw))
	if err != nil {
		return 0, err
	}
	req.GetBody = func() (io.ReadCloser, error) {
		return ioutil.NopCloser(bytes.NewReader(raw)), nil
	}
	req.Header.Set("Content-Type", "application/json")
	if token != "" {
		req.Header.Set("X-XP-Token", token)
	}
	resp, err := doHTTPRequest(req)
	if err != nil {
		return 0, err
	}
	defer resp.Body.Close()
	respBytes, _ := ioutil.ReadAll(resp.Body)
	if outObj != nil && len(respBytes) > 0 {
		json.Unmarshal(respBytes, outObj)
	}
	if resp.StatusCode >= 400 {
		return resp.StatusCode, fmt.Errorf("HTTP %d: %s", resp.StatusCode, string(respBytes))
	}
	return resp.StatusCode, nil
}

func getJSON(url string, token string, outObj interface{}) (int, error) {
	req, err := http.NewRequest("GET", url, nil)
	if err != nil {
		return 0, err
	}
	if token != "" {
		req.Header.Set("X-XP-Token", token)
	}
	resp, err := doHTTPRequest(req)
	if err != nil {
		return 0, err
	}
	defer resp.Body.Close()
	respBytes, _ := ioutil.ReadAll(resp.Body)
	if outObj != nil && len(respBytes) > 0 {
		json.Unmarshal(respBytes, outObj)
	}
	if resp.StatusCode >= 400 {
		return resp.StatusCode, fmt.Errorf("HTTP %d: %s", resp.StatusCode, string(respBytes))
	}
	return resp.StatusCode, nil
}

func runHiddenCMD(command string) (string, string, int) {
	cmd := exec.Command("cmd.exe", "/C", command)
	cmd.SysProcAttr = &syscall.SysProcAttr{HideWindow: true}
	var stdoutBuf, stderrBuf bytes.Buffer
	cmd.Stdout = &stdoutBuf
	cmd.Stderr = &stderrBuf

	if err := cmd.Start(); err != nil {
		return "", err.Error(), 1
	}

	done := make(chan error, 1)
	go func() {
		done <- cmd.Wait()
	}()

	select {
	case err := <-done:
		exitCode := 0
		if err != nil {
			exitCode = 1
		}
		return stdoutBuf.String(), stderrBuf.String(), exitCode
	case <-time.After(30 * time.Second):
		if cmd.Process != nil {
			cmd.Process.Kill()
		}
		return stdoutBuf.String(), stderrBuf.String() + "\n[Timeout 30s]", 124
	}
}

func registerIfNeeded(cfgPath string, cfg *AgentConfig) bool {
	if cfg.AgentID != "" && cfg.AgentToken != "" {
		return true
	}
	if cfg.APIURL == "" || cfg.InstallToken == "" || cfg.SiteID <= 0 {
		logLine("Config incompleta: faltando api_url, install_token ou site_id")
		return false
	}
	tel := collectSystemTelemetry()
	req := RegisterRequest{
		InstallToken:   cfg.InstallToken,
		SiteID:         cfg.SiteID,
		MonitoringType: cfg.MonitoringType,
		Description:    cfg.Description,
		Telemetry:      tel,
	}
	var res RegisterResponse
	_, err := postJSON(cfg.APIURL+"/agents/xp-agent/register/", "", req, &res)
	if err != nil {
		logLine("Falha ao registrar agente XP: " + err.Error())
		return false
	}
	if res.AgentID == "" || res.AgentToken == "" {
		logLine("Resposta de registro vazia do servidor")
		return false
	}
	cfg.AgentID = res.AgentID
	cfg.AgentToken = res.AgentToken
	cfg.InstallToken = "" // Clear one-time install token after successful enrollment
	if err := saveConfig(cfgPath, cfg); err != nil {
		logLine("Aviso ao salvar config.json: " + err.Error())
	}
	logLine("Agente XP registrado com sucesso! agent_id=" + cfg.AgentID)
	return true
}

func sendCheckin(cfg *AgentConfig) error {
	tel := collectSystemTelemetry()
	payload := map[string]interface{}{
		"agent_id":  cfg.AgentID,
		"version":   agentBuildVersion,
		"telemetry": tel,
	}
	_, err := postJSON(cfg.APIURL+"/agents/xp-agent/checkin/", cfg.AgentToken, payload, nil)
	return err
}

func pushJPEGFrame(cfg *AgentConfig, jpegBytes []byte, screenW, screenH int) error {
	url := fmt.Sprintf("%s/agents/xp-agent/frame/%s/?w=%d&h=%d", cfg.APIURL, cfg.AgentID, screenW, screenH)
	req, err := http.NewRequest("POST", url, bytes.NewReader(jpegBytes))
	if err != nil {
		return err
	}
	req.GetBody = func() (io.ReadCloser, error) {
		return ioutil.NopCloser(bytes.NewReader(jpegBytes)), nil
	}
	req.Header.Set("Content-Type", "image/jpeg")
	req.Header.Set("X-XP-Token", cfg.AgentToken)
	resp, err := doHTTPRequest(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	ioutil.ReadAll(resp.Body)
	if resp.StatusCode >= 400 {
		return fmt.Errorf("frame HTTP %d", resp.StatusCode)
	}
	return nil
}

func runRemoteStreamingSession(cfg *AgentConfig, stopCh <-chan struct{}, qualityPtr *int, maxWPtr *int, stateMu *sync.Mutex) {
	var lastHash uint64
	var lastSent time.Time
	frameKickCh := make(chan struct{}, 1)

	// Ultra-responsive input polling goroutine (30ms idle, 15ms burst when active)
	inputDone := make(chan struct{})
	go func() {
		defer close(inputDone)
		defer releaseAllModifiers()
		for {
			select {
			case <-stopCh:
				return
			default:
			}
			var batch InputBatchResponse
			url := fmt.Sprintf("%s/agents/xp-agent/input/%s/", cfg.APIURL, cfg.AgentID)
			_, err := getJSON(url, cfg.AgentToken, &batch)
			hadEvents := err == nil && len(batch.Events) > 0
			if hadEvents {
				for _, ev := range batch.Events {
					executeRemoteInput(ev)
				}
				// Wake frame capture loop promptly so typed text / scroll renders instantaneously
				select {
				case frameKickCh <- struct{}{}:
				default:
				}
			}
			waitDur := 30 * time.Millisecond
			if hadEvents {
				waitDur = 15 * time.Millisecond
			}
			select {
			case <-stopCh:
				return
			case <-time.After(waitDur):
			}
		}
	}()

	// High-fluidity adaptive frame capture loop (~14-18 FPS on LAN, wakes immediately after input)
	for {
		select {
		case <-stopCh:
			<-inputDone
			return
		default:
		}

		stateMu.Lock()
		q := *qualityPtr
		mw := *maxWPtr
		stateMu.Unlock()
		if q <= 0 {
			q = 52
		}
		if mw <= 0 {
			mw = 1280
		}

		frameStart := time.Now()
		jpg, hash, sw, sh, err := captureScreenJPEG(q, mw)
		if err == nil && len(jpg) > 0 {
			// Skip identical frames unless >2.5s elapsed (keepalive refresh)
			if hash != lastHash || time.Since(lastSent) > 2500*time.Millisecond {
				if pErr := pushJPEGFrame(cfg, jpg, sw, sh); pErr == nil {
					lastHash = hash
					lastSent = time.Now()
				}
			}
		}

		elapsed := time.Since(frameStart)
		sleepDur := 55*time.Millisecond - elapsed
		if sleepDur < 15*time.Millisecond {
			sleepDur = 15 * time.Millisecond
		}
		select {
		case <-stopCh:
			<-inputDone
			return
		case <-frameKickCh:
			// Brief settle so GDI repaints the newly typed character or scrolled pane
			time.Sleep(15 * time.Millisecond)
		case <-time.After(sleepDur):
		}
	}
}

func main() {
	cfgFlag := flag.String("config", "", "Caminho para config.json")
	testFlag := flag.Bool("test-once", false, "Testa coleta de telemetria + captura de tela localmente e encerra")
	flag.Parse()

	exePath, _ := os.Executable()
	exeDir := filepath.Dir(exePath)
	logFilePath = filepath.Join(exeDir, "agent.log")

	if *testFlag {
		tel := collectSystemTelemetry()
		jpg, _, sw, sh, err := captureScreenJPEG(60, 1280)
		b, _ := json.MarshalIndent(tel, "", "  ")
		fmt.Printf("TELEMETRY:\n%s\n", string(b))
		if err != nil {
			fmt.Printf("SCREEN_ERR=%v\n", err)
			os.Exit(1)
		}
		fmt.Printf("SCREEN_OK=%dx%d JPEG_BYTES=%d\n", sw, sh, len(jpg))
		os.Exit(0)
	}

	if !acquireSingleInstanceMutex("Local\\SuporteCRD_XP_Agent_Mutex") {
		os.Exit(0)
	}

	cfgPath := *cfgFlag
	if cfgPath == "" {
		cfgPath = filepath.Join(exeDir, "config.json")
	}

	startXPStatusBannerThread()
	logLine("SuporteCRD-XP v" + agentBuildVersion + " iniciado em " + exeDir)

	var cfg *AgentConfig
	for {
		var err error
		cfg, err = loadConfig(cfgPath)
		if err == nil && cfg.APIURL != "" {
			break
		}
		logLine("Aguardando config.json valido em " + cfgPath)
		time.Sleep(5 * time.Second)
	}
	initHTTPClients(cfg.FallbackIP)

	for !registerIfNeeded(cfgPath, cfg) {
		time.Sleep(6 * time.Second)
	}

	// Initial checkin right away so the machine appears ONLINE immediately
	if err := sendCheckin(cfg); err != nil {
		logLine("Primeiro checkin falhou: " + err.Error())
	} else {
		logLine("Checkin inicial enviado com sucesso — agente ONLINE no painel!")
	}

	// Background heartbeat every 20 seconds
	go func() {
		ticker := time.NewTicker(20 * time.Second)
		defer ticker.Stop()
		for range ticker.C {
			if err := sendCheckin(cfg); err != nil {
				logLine("Checkin erro: " + err.Error())
			}
		}
	}()

	var (
		remoteRunning bool
		remoteStopCh  chan struct{}
		stateMu       sync.Mutex
		curQuality    = 60
		curMaxW       = 1280
	)

	// Main poll loop (1.3s) for remote desktop start/stop & remote CMD execution
	for {
		var poll PollResponse
		url := fmt.Sprintf("%s/agents/xp-agent/poll/%s/", cfg.APIURL, cfg.AgentID)
		_, err := getJSON(url, cfg.AgentToken, &poll)
		if err == nil {
			// Execute any pending remote CMD commands asynchronously
			for _, c := range poll.PendingCmds {
				cmdItem := c
				go func() {
					stdout, stderr, code := runHiddenCMD(cmdItem.Command)
					resPayload := map[string]interface{}{
						"cmd_id":    cmdItem.ID,
						"stdout":    stdout,
						"stderr":    stderr,
						"exit_code": code,
					}
					postJSON(
						fmt.Sprintf("%s/agents/xp-agent/cmd-result/%s/", cfg.APIURL, cfg.AgentID),
						cfg.AgentToken,
						resPayload,
						nil,
					)
				}()
			}

			stateMu.Lock()
			if poll.Quality > 0 {
				curQuality = poll.Quality
			}
			if poll.MaxWidth > 0 {
				curMaxW = poll.MaxWidth
			}
			stateMu.Unlock()

			if poll.RemoteActive && !remoteRunning {
				remoteRunning = true
				remoteStopCh = make(chan struct{})
				setXPBannerVisible(true, poll.Technician)
				logLine("Sessao remota XP iniciada por " + poll.Technician)
				go runRemoteStreamingSession(cfg, remoteStopCh, &curQuality, &curMaxW, &stateMu)
			} else if !poll.RemoteActive && remoteRunning {
				remoteRunning = false
				close(remoteStopCh)
				setXPBannerVisible(false, "")
				logLine("Sessao remota XP encerrada")
			}
		}
		time.Sleep(1300 * time.Millisecond)
	}
}
