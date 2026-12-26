package main

import (
	"bytes"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"

	"github.com/mykhailokishko/specforge-ai/go-services/internal/ratelimit"
)

func TestGateway_ScrubsSecretsAndStreamsSSE(t *testing.T) {
	var receivedBody string
	var receivedRedactionHeader string
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/api/v1/audits/stream" {
			b, _ := io.ReadAll(r.Body)
			receivedBody = string(b)
			receivedRedactionHeader = r.Header.Get("X-SpecForge-Edge-Redactions")
			w.Header().Set("Content-Type", "text/event-stream")
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write([]byte("event: node_started\ndata: {\"node\":\"RetrieveSpec\"}\n\n"))
			return
		}
		w.WriteHeader(http.StatusOK)
	}))
	defer upstream.Close()

	target, _ := url.Parse(upstream.URL)
	gw := httptest.NewServer(newGatewayHandler(target, ratelimit.NewIPLimiter(10, 10)))
	defer gw.Close()

	dummyKey := "AIza" + "SyDummyKeyValue1234567890abcdefghij"
	payload := `{"project_slug":"demo","code_or_task":"api_key = '` + dummyKey + `'"}`
	resp, err := http.Post(gw.URL+"/api/v1/audits/stream", "application/json", bytes.NewBufferString(payload))
	if err != nil {
		t.Fatalf("post failed: %v", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	if strings.Contains(receivedBody, "SyDummy") {
		t.Fatalf("secret reached upstream unredacted: %s", receivedBody)
	}
	if receivedRedactionHeader != "1" {
		t.Fatalf("expected X-SpecForge-Edge-Redactions=1, got %q", receivedRedactionHeader)
	}
	out, _ := io.ReadAll(resp.Body)
	if !strings.Contains(string(out), "RetrieveSpec") {
		t.Fatalf("expected SSE stream passthrough, got %s", string(out))
	}
}

func TestGateway_EnforcesRateLimit(t *testing.T) {
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))
	defer upstream.Close()

	target, _ := url.Parse(upstream.URL)
	gw := httptest.NewServer(newGatewayHandler(target, ratelimit.NewIPLimiter(1, 2)))
	defer gw.Close()

	for i := 0; i < 2; i++ {
		r, err := http.Get(gw.URL + "/api/v1/health")
		if err != nil || r.StatusCode != http.StatusOK {
			t.Fatalf("expected request %d to pass", i)
		}
		r.Body.Close()
	}

	r, err := http.Get(gw.URL + "/api/v1/health")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	defer r.Body.Close()
	if r.StatusCode != http.StatusTooManyRequests {
		t.Fatalf("expected 429 on burst overflow, got %d", r.StatusCode)
	}
}

func TestGateway_RootHealthcheckReturns200(t *testing.T) {
	target, _ := url.Parse("http://127.0.0.1:1") // Unreachable upstream must not block root healthcheck
	gw := httptest.NewServer(newGatewayHandler(target, ratelimit.NewIPLimiter(10, 10)))
	defer gw.Close()

	resp, err := http.Get(gw.URL + "/")
	if err != nil {
		t.Fatalf("root healthcheck failed: %v", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		t.Fatalf("expected 200 on /, got %d", resp.StatusCode)
	}
}
