package scrubber

import (
	"encoding/json"
	"regexp"
	"strings"
)

type patternRule struct {
	name string
	re   *regexp.Regexp
	mask string
}

var rules = []patternRule{
	{name: "aws_access_key", re: regexp.MustCompile(`AKIA[0-9A-Z]{16}`), mask: "[REDACTED_AWS_KEY]"},
	{name: "gemini_api_key", re: regexp.MustCompile(`(?:AIza[0-9A-Za-z\-_]{30,}|AQ\.[0-9A-Za-z\-_]{25,})`), mask: "[REDACTED_GEMINI_KEY]"},
	{name: "openai_anthropic_key", re: regexp.MustCompile(`sk-(?:ant-|proj-)?[A-Za-z0-9\-_]{20,}`), mask: "[REDACTED_API_KEY]"},
	{name: "github_token", re: regexp.MustCompile(`(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})`), mask: "[REDACTED_GITHUB_TOKEN]"},
	{name: "slack_token", re: regexp.MustCompile(`xox[baprs]-[A-Za-z0-9\-]{10,}`), mask: "[REDACTED_SLACK_TOKEN]"},
	{name: "private_key_pem", re: regexp.MustCompile(`-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----`), mask: "[REDACTED_PRIVATE_KEY]"},
	{name: "bearer_token", re: regexp.MustCompile(`(?i)Bearer\s+[A-Za-z0-9\-._~+/]+=*`), mask: "Bearer [REDACTED_TOKEN]"},
	{name: "jwt_token", re: regexp.MustCompile(`eyJ[A-Za-z0-9\-_]+\.eyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+`), mask: "[REDACTED_JWT]"},
	{name: "db_uri_password", re: regexp.MustCompile(`(postgres(?:ql)?|mysql|redis|mongodb)://([^:\s]+):([^@\s]+)@`), mask: "$1://$2:[REDACTED_PASS]@"},
	{name: "env_secret", re: regexp.MustCompile(`(?i)\b(API_KEY|SECRET_KEY|PASSWORD|PRIVATE_KEY|ACCESS_TOKEN|AUTH_TOKEN|DB_PASS|SECRET)\s*[:=]\s*["']?[^\[\s"'\n][^\s"'\n]{5,}["']?`), mask: "$1=[REDACTED_SECRET]"},
}

// Result holds scrubbed text and count of redactions performed.
type Result struct {
	Text           string
	RedactionCount int
	MatchedRules   []string
}

// ScrubText redacts sensitive credentials from arbitrary text/code diffs.
func ScrubText(input string) Result {
	if input == "" {
		return Result{Text: "", RedactionCount: 0}
	}
	out := input
	total := 0
	var matched []string
	for _, r := range rules {
		matches := r.re.FindAllStringIndex(out, -1)
		if len(matches) > 0 {
			total += len(matches)
			matched = append(matched, r.name)
			out = r.re.ReplaceAllString(out, r.mask)
		}
	}
	return Result{
		Text:           out,
		RedactionCount: total,
		MatchedRules:   matched,
	}
}

// ScrubJSONFields scrubs string values inside a JSON object payload recursively.
func ScrubJSONFields(raw []byte) ([]byte, int, error) {
	var payload any
	if err := json.Unmarshal(raw, &payload); err != nil {
		return nil, 0, err
	}
	total := 0
	cleaned := scrubAny(payload, &total)
	out, err := json.Marshal(cleaned)
	return out, total, err
}

func scrubAny(v any, count *int) any {
	switch val := v.(type) {
	case string:
		if strings.TrimSpace(val) == "" {
			return val
		}
		res := ScrubText(val)
		*count += res.RedactionCount
		return res.Text
	case map[string]any:
		m := make(map[string]any, len(val))
		for k, item := range val {
			m[k] = scrubAny(item, count)
		}
		return m
	case []any:
		arr := make([]any, len(val))
		for i, item := range val {
			arr[i] = scrubAny(item, count)
		}
		return arr
	default:
		return val
	}
}
