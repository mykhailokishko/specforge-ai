package main

import (
	"bytes"
	"io"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"strconv"
	"strings"

	"github.com/mykhailokishko/specforge-ai/go-services/internal/ratelimit"
	"github.com/mykhailokishko/specforge-ai/go-services/internal/scrubber"
)

func newGatewayHandler(target *url.URL, limiter *ratelimit.IPLimiter) http.Handler {
	proxy := httputil.NewSingleHostReverseProxy(target)
	proxy.FlushInterval = -1 // Zero-buffering for SSE streaming
	origDirector := proxy.Director
	proxy.Director = func(req *http.Request) {
		origDirector(req)
		req.Host = target.Host
	}

	mux := http.NewServeMux()
	healthResp := func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"status":"ok","service":"go-gateway"}`))
	}
	mux.HandleFunc("/gateway/health", healthResp)

	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/" && (r.Method == http.MethodGet || r.Method == http.MethodHead) {
			healthResp(w, r)
			return
		}
		// CORS for frontend (configurable via GATEWAY_CORS_ORIGIN)
		corsOrigin := os.Getenv("GATEWAY_CORS_ORIGIN")
		if corsOrigin == "" {
			corsOrigin = "*"
		}
		w.Header().Set("Access-Control-Allow-Origin", corsOrigin)
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type, Authorization")
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusNoContent)
			return
		}

		ip, _, err := net.SplitHostPort(r.RemoteAddr)
		if err != nil {
			ip = r.RemoteAddr
		}
		if !limiter.Allow(ip) {
			w.Header().Set("Retry-After", "1")
			http.Error(w, `{"detail":"gateway rate limit exceeded"}`, http.StatusTooManyRequests)
			return
		}

		// Edge secret scrubbing on JSON audit/chat/project payloads
		if r.Method == http.MethodPost && strings.Contains(r.Header.Get("Content-Type"), "application/json") && r.Body != nil {
			body, err := io.ReadAll(io.LimitReader(r.Body, 2<<20))
			_ = r.Body.Close()
			if err != nil {
				http.Error(w, `{"detail":"failed to read body"}`, http.StatusBadRequest)
				return
			}
			if len(body) > 0 {
				if cleaned, count, err := scrubber.ScrubJSONFields(body); err == nil {
					body = cleaned
					if count > 0 {
						r.Header.Set("X-SpecForge-Edge-Redactions", strconv.Itoa(count))
					}
				}
			}
			r.Body = io.NopCloser(bytes.NewReader(body))
			r.ContentLength = int64(len(body))
			r.Header.Set("Content-Length", strconv.Itoa(len(body)))
		}

		proxy.ServeHTTP(w, r)
	})

	return mux
}

func envFloat(key string, fallback float64) float64 {
	if v := os.Getenv(key); v != "" {
		if f, err := strconv.ParseFloat(v, 64); err == nil {
			return f
		}
	}
	return fallback
}

func envInt(key string, fallback int) int {
	if v := os.Getenv(key); v != "" {
		if n, err := strconv.Atoi(v); err == nil {
			return n
		}
	}
	return fallback
}

func main() {
	backendRaw := os.Getenv("BACKEND_URL")
	if backendRaw == "" {
		backendRaw = "http://localhost:8000"
	}
	target, err := url.Parse(backendRaw)
	if err != nil {
		log.Fatalf("invalid BACKEND_URL: %v", err)
	}

	port := os.Getenv("PORT")
	if port == "" {
		port = os.Getenv("GATEWAY_PORT")
	}
	if port == "" {
		port = "8080"
	}

	limiter := ratelimit.NewIPLimiter(
		envFloat("GATEWAY_RATE_LIMIT_RPS", 20),
		envInt("GATEWAY_RATE_LIMIT_BURST", 40),
	)

	log.Printf("SpecForge Go Gateway listening on :%s -> %s", port, target.String())
	if err := http.ListenAndServe(":"+port, newGatewayHandler(target, limiter)); err != nil {
		log.Fatal(err)
	}
}
