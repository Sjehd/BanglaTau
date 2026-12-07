package normalize

import "strings"

// Coalesce consecutive same-role messages with double newline.
// This eliminates strict-provider HTTP 400 errors caused by duplicate roles.
func Coalesce(raw []string) []string {
	if len(raw) == 0 {
		return raw
	}
	out := make([]string, 0, len(raw))
	prevRole := ""
	for _, line := range raw {
		role := detectRole(line)
		if role == prevRole && len(out) > 0 && role != "" {
			out[len(out)-1] += "\n\n" + line
		} else {
			out = append(out, line)
		}
		if role != "" {
			prevRole = role
		}
	}
	return out
}

// EnsureSystemFirst moves system messages to the start.
func EnsureSystemFirst(messages []string) []string {
	var systemMsgs, otherMsgs []string
	for _, m := range messages {
		if detectRole(m) == "system" {
			systemMsgs = append(systemMsgs, m)
		} else {
			otherMsgs = append(otherMsgs, m)
		}
	}
	return append(systemMsgs, otherMsgs...)
}

func detectRole(line string) string {
	lower := strings.ToLower(strings.TrimSpace(line))
	switch {
	case strings.HasPrefix(line, "<|system|>"), strings.HasPrefix(lower, "system:"):
		return "system"
	case strings.HasPrefix(line, "<|user|>"), strings.HasPrefix(lower, "user:"):
		return "user"
	case strings.HasPrefix(line, "<|assistant|>"), strings.HasPrefix(lower, "assistant:"):
		return "assistant"
	case strings.HasPrefix(line, "<|tool|>"), strings.HasPrefix(lower, "tool:"):
		return "tool"
	default:
		return ""
	}
}

// ResolveAlias resolves model aliases before dispatch.
func ResolveAlias(model string, aliases map[string]string) string {
	if alias, ok := aliases[model]; ok {
		return alias
	}
	return model
}
