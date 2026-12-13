package ratelimit

import (
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func TestRateLimiterConcurrency(t *testing.T) {
	limiter := NewIPLimiter(5, 10)
	var allowed atomic.Int32
	var denied atomic.Int32

	var wg sync.WaitGroup
	for i := 0; i < 50; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if limiter.Allow("10.0.0.1") {
				allowed.Add(1)
			} else {
				denied.Add(1)
			}
		}()
	}
	wg.Wait()

	if allowed.Load() != 10 {
		t.Fatalf("expected exactly 10 burst requests allowed, got %d", allowed.Load())
	}
	if denied.Load() != 40 {
		t.Fatalf("expected 40 requests denied, got %d", denied.Load())
	}

	// Separate IP must have independent bucket
	if !limiter.Allow("10.0.0.2") {
		t.Fatalf("expected independent IP bucket to allow request")
	}

	// Wait for token refill (~250ms at 5 rps = >1 token)
	time.Sleep(250 * time.Millisecond)
	if !limiter.Allow("10.0.0.1") {
		t.Fatalf("expected token refill after 250ms")
	}
}
