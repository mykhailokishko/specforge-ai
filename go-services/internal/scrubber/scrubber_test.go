package scrubber

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestScrubText_RedactsAllSensitivePatterns(t *testing.T) {
	geminiDummy := "AIza" + "SyDummyKeyValue1234567890abcdefghij"
	geminiAQDummy := "AQ." + "AbDummyAuthKeyValue1234567890abcdefghij"
	githubDummy := "ghp_" + "1234567890abcdefghijklmnopqrstuv"
	slackDummy := "xoxb-" + "1234567890-abcdefghij"
	anthropicDummy := "sk-ant-" + "api03-1234567890abcdefghijklmnop"
	awsDummy := "AKIA" + "IOSFODNN7EXAMPLE"
	jwtDummy := "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9." + "eyJzdWIiOiIxMjMifQ." + "signaturepart123"
	input := "\nGEMINI_API_KEY=" + geminiDummy +
		"\nGEMINI_AUTH_KEY=" + geminiAQDummy +
		"\nGH=" + githubDummy +
		"\nSLACK=" + slackDummy +
		"\nANTHROPIC=" + anthropicDummy +
		"\nAWS=" + awsDummy +
		"\nAUTH=\"Bearer " + jwtDummy + "\"" +
		"\nDB_URL=\"postgresql://admin:supersecret99@db:5432/specforge\"\n" +
		"PASSWORD: \"my_prod_password_123\"\n" +
		"-----BEGIN RSA PRIVATE KEY-----\nabc123secretkey\n-----END RSA PRIVATE KEY-----\n"

	res := ScrubText(input)
	if res.RedactionCount < 9 {
		t.Fatalf("expected at least 9 redactions, got %d (%v)", res.RedactionCount, res.MatchedRules)
	}
	for _, leaked := range []string{"SyDummy", "AbDummyAuthKey", "ghp_123456", "xoxb-123456", "api03-1234", "IOSFODNN7EXAMPLE", "supersecret99", "my_prod_password_123", "abc123secretkey"} {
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
	geminiDummy := "AIza" + "SyDummyKeyValue1234567890abcdefghij"
	raw := []byte(`{"project_slug":"demo","code_or_task":"key = '` + geminiDummy + `'","meta":{"note":"Bearer mytokenvalue12345"}}`)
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
	if strings.Contains(string(cleaned), "SyDummy") || strings.Contains(string(cleaned), "mytokenvalue12345") {
		t.Fatalf("secrets leaked in JSON output: %s", string(cleaned))
	}
}
