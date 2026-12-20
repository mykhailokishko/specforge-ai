package client

import (
	"context"
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestStreamAudit_ParsesChunkedSSEAndFinalReport(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		flusher, _ := w.(http.Flusher)

		events := []string{
			"event: node_started\ndata: {\"node\":\"RetrieveSpec\"}\n\n",
			"event: rate_limit_wait\ndata: {\"wait_ms\":450}\n\n",
			"event: final_report\ndata: {\"session_id\":\"sess-1\",\"status\":\"FAIL\",\"compliance_score\":42,\"violations\":[{\"severity\":\"BLOCKER\",\"rule_violated\":\"Idempotency\",\"explanation\":\"Missing lock\"}],\"telemetry\":{\"model_used\":\"gemini-2.5-flash\",\"fallback_used\":false}}\n\n",
		}
		for _, e := range events {
			_, _ = fmt.Fprint(w, e)
			if flusher != nil {
				flusher.Flush()
			}
		}
	}))
	defer srv.Close()

	c := New(srv.URL)
	var seen []string
	report, err := c.StreamAudit(context.Background(), "demo", "def pay(): pass", func(ev SSEEvent) {
		seen = append(seen, ev.Event)
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if len(seen) != 3 {
		t.Fatalf("expected 3 events, got %d (%v)", len(seen), seen)
	}
	if report.Status != "FAIL" || report.ComplianceScore != 42 || len(report.Violations) != 1 {
		t.Fatalf("unexpected report: %+v", report)
	}
}

func TestStreamAudit_SurfacesServerErrorEvent(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		_, _ = fmt.Fprint(w, "event: error\ndata: {\"detail\":\"Gemini quota exhausted\"}\n\n")
	}))
	defer srv.Close()

	c := New(srv.URL)
	_, err := c.StreamAudit(context.Background(), "demo", "def pay(): pass", nil)
	if err == nil || err.Error() != "server error: Gemini quota exhausted" {
		t.Fatalf("expected server error detail, got: %v", err)
	}
}

func TestGetSession_RestoresSessionDetail(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet || r.URL.Path != "/api/v1/audits/sess-42" {
			t.Fatalf("unexpected request: %s %s", r.Method, r.URL.Path)
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = fmt.Fprint(w, `{"session_id":"sess-42","project_slug":"payment-idempotency-api","code_or_task":"def pay(): pass","final_report":{"session_id":"sess-42","status":"PASS","compliance_score":100,"summary":"ok"},"visited_nodes":["RetrieveSpec","AuditCodeDiff","FinalizePassReport"],"trace_spans":[{"trace_id":"t1","node":"RetrieveSpec","latency_ms":12,"detail":"matched 2"}],"chat_history":[{"role":"user","content":"why?"},{"role":"assistant","content":"looks good"}]}`)
	}))
	defer srv.Close()

	c := New(srv.URL)
	detail, err := c.GetSession(context.Background(), "sess-42")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if detail.SessionID != "sess-42" || detail.ProjectSlug != "payment-idempotency-api" {
		t.Fatalf("unexpected session metadata: %+v", detail)
	}
	if detail.FinalReport == nil || detail.FinalReport.Status != "PASS" {
		t.Fatalf("expected restored PASS report, got: %+v", detail.FinalReport)
	}
	if len(detail.VisitedNodes) != 3 || len(detail.TraceSpans) != 1 || len(detail.ChatHistory) != 2 {
		t.Fatalf("unexpected graph/chat lengths: %+v", detail)
	}
}
