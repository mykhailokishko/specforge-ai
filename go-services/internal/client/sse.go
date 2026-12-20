package client

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"
	"time"
)

type Project struct {
	ID          string `json:"id"`
	Slug        string `json:"slug"`
	Name        string `json:"name"`
	Description string `json:"description"`
	ChunkCount  int    `json:"chunk_count"`
}

type Violation struct {
	Severity     string `json:"severity"`
	RuleViolated string `json:"rule_violated"`
	Explanation  string `json:"explanation"`
	SuggestedFix string `json:"suggested_fix"`
	LineHint     string `json:"line_hint"`
}

type Telemetry struct {
	Provider        string `json:"provider"`
	ModelUsed       string `json:"model_used"`
	ToolCalls       int    `json:"tool_calls"`
	TokensUsed      int    `json:"tokens_used"`
	LatencyMs       int    `json:"latency_ms"`
	RateLimitWaitMs int    `json:"rate_limit_wait_ms"`
	FallbackUsed    bool   `json:"fallback_used"`
	CacheHit        bool   `json:"cache_hit"`
	Redactions      int    `json:"redactions"`
}

type AuditReport struct {
	SessionID       string      `json:"session_id"`
	Status          string      `json:"status"`
	ComplianceScore int         `json:"compliance_score"`
	NotInSpec       bool        `json:"not_in_spec"`
	Summary             string      `json:"summary"`
	Violations          []Violation `json:"violations"`
	ClarifyingQuestions []string    `json:"clarifying_questions"`
	GeneratedTests      []string    `json:"generated_tests"`
	PatchDiff       string      `json:"patch_diff"`
	Telemetry       Telemetry   `json:"telemetry"`
}

type TraceSpan struct {
	TraceID         string   `json:"trace_id"`
	Node            string   `json:"node"`
	Tool            *string  `json:"tool,omitempty"`
	SimilarityScore *float64 `json:"similarity_score,omitempty"`
	LatencyMs       int      `json:"latency_ms"`
	Detail          string   `json:"detail"`
}

type SessionChatTurn struct {
	Role    string `json:"role"`
	Content string `json:"content"`
}

type SessionDetail struct {
	SessionID    string            `json:"session_id"`
	ProjectSlug  string            `json:"project_slug"`
	CodeOrTask   string            `json:"code_or_task"`
	FinalReport  *AuditReport      `json:"final_report"`
	VisitedNodes []string          `json:"visited_nodes"`
	TraceSpans   []TraceSpan       `json:"trace_spans"`
	ChatHistory  []SessionChatTurn `json:"chat_history"`
}

type SSEEvent struct {
	Event string
	Data  map[string]any
	Raw   string
}

type Client struct {
	BaseURL    string
	HTTPClient *http.Client
}

func New(baseURL string) *Client {
	return &Client{
		BaseURL: strings.TrimRight(baseURL, "/"),
		HTTPClient: &http.Client{
			Timeout: 60 * time.Second,
		},
	}
}

func (c *Client) Health(ctx context.Context) (map[string]any, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, c.BaseURL+"/api/v1/health", nil)
	if err != nil {
		return nil, err
	}
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 400 {
		return nil, fmt.Errorf("health check failed: HTTP %d", resp.StatusCode)
	}
	var out map[string]any
	err = json.NewDecoder(resp.Body).Decode(&out)
	return out, err
}

func (c *Client) ListProjects(ctx context.Context) ([]Project, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, c.BaseURL+"/api/v1/projects", nil)
	if err != nil {
		return nil, err
	}
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 400 {
		return nil, fmt.Errorf("list projects failed: HTTP %d", resp.StatusCode)
	}
	var projects []Project
	err = json.NewDecoder(resp.Body).Decode(&projects)
	return projects, err
}

func (c *Client) IndexSpec(ctx context.Context, slug, name, markdown string) error {
	body, _ := json.Marshal(map[string]string{
		"slug":        slug,
		"name":        name,
		"description": "Indexed via specforge CLI",
		"spec_text":   markdown,
	})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.BaseURL+"/api/v1/projects", bytes.NewReader(body))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 400 {
		raw, _ := io.ReadAll(resp.Body)
		return fmt.Errorf("index failed (%d): %s", resp.StatusCode, string(raw))
	}
	return nil
}

func (c *Client) StreamAudit(ctx context.Context, projectSlug, codeOrTask string, onEvent func(SSEEvent)) (*AuditReport, error) {
	body, _ := json.Marshal(map[string]string{
		"project_slug": projectSlug,
		"code_or_task": codeOrTask,
	})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.BaseURL+"/api/v1/audits/stream", bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Accept", "text/event-stream")

	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 400 {
		raw, _ := io.ReadAll(resp.Body)
		return nil, fmt.Errorf("audit failed (%d): %s", resp.StatusCode, string(raw))
	}

	scanner := bufio.NewScanner(resp.Body)
	scanner.Buffer(make([]byte, 0, 64*1024), 4*1024*1024)

	var currentEvent string
	var dataBuf strings.Builder
	var finalReport *AuditReport
	var streamErr error

	flush := func() {
		raw := strings.TrimSpace(dataBuf.String())
		if raw == "" && currentEvent == "" {
			return
		}
		ev := SSEEvent{Event: currentEvent, Raw: raw}
		var parsed map[string]any
		if err := json.Unmarshal([]byte(raw), &parsed); err == nil {
			ev.Data = parsed
		}
		if currentEvent == "error" {
			detail := raw
			if msg, ok := parsed["detail"].(string); ok && msg != "" {
				detail = msg
			}
			streamErr = fmt.Errorf("server error: %s", detail)
		}
		if currentEvent == "final_report" && raw != "" {
			var rep AuditReport
			if err := json.Unmarshal([]byte(raw), &rep); err == nil {
				finalReport = &rep
			}
		}
		if onEvent != nil {
			onEvent(ev)
		}
		currentEvent = ""
		dataBuf.Reset()
	}

	for scanner.Scan() {
		line := scanner.Text()
		if line == "" {
			flush()
			if streamErr != nil {
				return nil, streamErr
			}
			continue
		}
		if strings.HasPrefix(line, "event:") {
			currentEvent = strings.TrimSpace(strings.TrimPrefix(line, "event:"))
		} else if strings.HasPrefix(line, "data:") {
			if dataBuf.Len() > 0 {
				dataBuf.WriteByte('\n')
			}
			dataBuf.WriteString(strings.TrimSpace(strings.TrimPrefix(line, "data:")))
		}
	}
	flush()
	if streamErr != nil {
		return nil, streamErr
	}

	if err := scanner.Err(); err != nil {
		return finalReport, err
	}
	if finalReport == nil {
		return nil, fmt.Errorf("stream ended without final_report event")
	}
	return finalReport, nil
}

func (c *Client) GetSession(ctx context.Context, sessionID string) (*SessionDetail, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, fmt.Sprintf("%s/api/v1/audits/%s", c.BaseURL, url.PathEscape(sessionID)), nil)
	if err != nil {
		return nil, err
	}
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 400 {
		raw, _ := io.ReadAll(resp.Body)
		return nil, fmt.Errorf("get session failed (%d): %s", resp.StatusCode, string(raw))
	}
	var detail SessionDetail
	if err := json.NewDecoder(resp.Body).Decode(&detail); err != nil {
		return nil, err
	}
	return &detail, nil
}

func (c *Client) FollowUpChat(ctx context.Context, sessionID, message string) (string, error) {
	body, _ := json.Marshal(map[string]string{"message": message})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, fmt.Sprintf("%s/api/v1/audits/%s/chat", c.BaseURL, sessionID), bytes.NewReader(body))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 400 {
		raw, _ := io.ReadAll(resp.Body)
		return "", fmt.Errorf("chat failed (%d): %s", resp.StatusCode, string(raw))
	}
	var out struct {
		Reply string `json:"reply"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&out); err != nil {
		return "", err
	}
	return out.Reply, nil
}
