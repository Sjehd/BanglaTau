package ledger

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

// Ledger is a thread-safe append-only JSONL spend ledger grouped by Run-ID.
type Ledger struct {
	mu      sync.Mutex
	baseDir string
}

// NewLedger creates a ledger with the given base directory.
func NewLedger(baseDir string) *Ledger {
	if baseDir == "" {
		baseDir = "ledger"
	}
	return &Ledger{baseDir: baseDir}
}

func (l *Ledger) pathFor(runID string) string {
	safe := sanitizeFilename(runID)
	return filepath.Join(l.baseDir, safe+".jsonl")
}

// Append appends a spend entry for the given runID.
func (l *Ledger) Append(runID string, usd float64, model string, upstream string) error {
	l.mu.Lock()
	defer l.mu.Unlock()

	if err := os.MkdirAll(l.baseDir, 0o755); err != nil {
		return fmt.Errorf("create ledger dir: %w", err)
	}
	entry := map[string]any{
		"run_id":    runID,
		"timestamp": time.Now().UTC().Format(time.RFC3339),
		"usd":       usd,
		"model":     model,
		"upstream":  upstream,
	}
	b, err := json.Marshal(entry)
	if err != nil {
		return err
	}
	f, err := os.OpenFile(l.pathFor(runID), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		return err
	}
	defer f.Close()
	_, err = f.WriteString(string(b) + "\n")
	return err
}

func sanitizeFilename(s string) string {
	invalid := `<>:"/\|?*`
	result := s
	for _, c := range invalid {
		result = strings.ReplaceAll(result, string(c), "_")
	}
	result = strings.TrimSpace(result)
	if result == "" {
		return "run_undefined"
	}
	return result
}
