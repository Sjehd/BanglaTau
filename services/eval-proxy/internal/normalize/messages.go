package normalize

import (
	"strings"
)

// Coalesce consecutive same-role messages with double newline.
// This eliminates strict-provider HTTP 400 errors caused by duplicate roles.
func Coalesce(raw []string) (result []string) {
	if len(raw) == 0 {
		return raw
	}
	result = make([]string, 0, len(raw))
	prevRole := ""
	for _, line := range raw {
		role := detectRole(line, prevRole)
		if role == prevRole && len(result) > 0 {
			result[len(result)-1] += "\n\n" + line
		} else {
			result = append(result, line)
		}
		prevRole = role
	}
	return result
}

// Ensure system messages appear at the start.
func EnsureSystemFirst(messages []string) []string {
	var systemMsgs, otherMsgs []string
	for _, m := range messages {
		if strings.HasPrefix(strings.ToLower(m), "system:") ||
			strings.HasPrefix(m, "<|system|>") {
			systemMsgs = append(systemMsgs, m)
		} else {
			otherMsgs = append(otherMsgs, m)
		}
	}
	result := append(systemMsgs, otherMsgs...)
	// Validate trailing-role rules (simplified)
	return result
}

// Detect the role of a message line.
func detectRole(line string, prevRole string) string {
	switch {
	case strings.HasPrefix(line, "<|system|>"):
		return "system"
	case strings.HasPrefix(strings.ToLower(line), "system:"):
		return "system"
	case strings.HasPrefix(line, "<|user|>"):
		return "user"
	case strings.HasPrefix(strings.ToLower(line), "user:"):
		return "user"
	case strings.HasPrefix(line, "<|assistant|>"):
		return "assistant"
	case strings.HasPrefix(strings.ToLower(line), "assistant:"):
		return "assistant"
	case strings.HasPrefix(line, "<|tool|>"):
		return "tool"
	default:
		return prevRole // fall back to previous role
	}
}

// Resolve model aliases before dispatch.
func ResolveAlias(model string, aliases map[string]string) string {
	if alias, ok := aliases[model]; ok {
		return alias
	}
	return model
}

// ModelNotFoundDiagnostic returns a diagnostic wrapped error for when
// the upstream model is not found, with BanglaTau-specific guidance.
func ModelNotFoundDiagnostic(model string) error {
	return &modelNotFoundError{model: model}
}

type modelNotFoundError struct {
	model string
}

func (e *modelNotFoundError) Error() string {
	return "model_not_found_diagnostic: model " + e.model +
		" not found in upstream providers; " +
		"check BANGLATAU_PROXY_URL and model aliases; " +
		"supported providers: openai, anthropic, gemini, ollama, local"
}
