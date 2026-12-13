package scrubber

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestScrubText_RedactsAllSensitivePatterns(t *testing.T) {
	input := `
GEMINI_API_KEY=AIzaSyDummyKeyValue1234567890abcdefghij
ANTHROPIC=sk-ant-api03-1234567890abcdefghijklmnop
AWS=AKIAIOSFODNN7EXAMPLE
AUTH="Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjMifQ.signaturepart123"
DB_URL="postgresql://admin:supersecret99@db:5432/specforge"
PASSWORD="my_prod_password_123"
`
	res := ScrubText(input)
	if res.RedactionCount < 5 {
		t.Fatalf("expected at least 5 redactions, got %d", res.RedactionCount)
	}
	for _, leaked := range []string{"AIzaSyDummy", "sk-ant-api03", "AKIAIOSFODNN7EXAMPLE", "supersecret99", "my_prod_password_123"} {
		if strings.Contains(res.Text, leaked) {
			t.Errorf("secret %q was not redacted: %s", leaked, res.Text)
		}
	}
}

func TestScrubText_NoFalsePositivesOnNormalCode(t *testing.T) {
	input := `
def create_payment(order_id: str, idempotency_key: str) -> dict:
    # sk_test_description is just a variable comment, not a key
    user_uuid = "550e8400-e29b-41d4-a716-446655440000"
    return {"order_id": order_id, "key": idempotency_key}
`
	res := ScrubText(input)
	if res.RedactionCount != 0 {
		t.Fatalf("expected 0 redactions on clean code, got %d (%v)", res.RedactionCount, res.MatchedRules)
	}
	if res.Text != input {
		t.Fatalf("clean code was unexpectedly modified")
	}
}

func TestScrubJSONFields_NestedPayload(t *testing.T) {
	raw := []byte(`{"project_slug":"demo","code_or_task":"key = 'AIzaSyDummyKeyValue1234567890abcdefghij'","meta":{"note":"Bearer mytokenvalue12345"}}`)
	cleaned, count, err := ScrubJSONFields(raw)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if count != 2 {
		t.Fatalf("expected 2 redactions, got %d", count)
	}
	var parsed map[string]any
	if err := json.Unmarshal(cleaned, &parsed); err != nil {
		t.Fatalf("invalid json output: %v", err)
	}
	if strings.Contains(string(cleaned), "AIzaSyDummy") || strings.Contains(string(cleaned), "mytokenvalue12345") {
		t.Fatalf("secrets leaked in JSON output: %s", string(cleaned))
	}
}
