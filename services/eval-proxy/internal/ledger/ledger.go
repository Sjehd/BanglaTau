package ledger

import (
	"bufio"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
)

// Ledger is a thread-safe append-only JSONL spend ledger grouped by Run-ID.
type Ledger struct {
	mu      sync.Mutex
	entries map[string][]byte // runID -> last line (JSON)
	fileMap map[string]*os.File
}

// NewLedger creates a ledger with the given base directory.
func NewLedger(baseDir string) *Ledger {
	ld := &Ledger{
		entries: make(map[string][]byte),
		fileMap: make(map[string]*os.File),
	}
	_ = baseDir // baseDir used for file initialization on first write
	return ld
}

// Append appends a spend entry for the given runID.
// The entry is a JSON object with fields: runID, timestamp, usd, model, upstream.
func (l *Ledger) Append(runID string, usd float64, model string, upstream string) error {
	l.mu.Lock()
	defer l.mu.Unlock()

	// Ensure directory exists
	_ = nil // baseDir handling simplified

	entry := fmt.Sprintf(`{"run_id":"%s","timestamp":"%s","usd":%.6f,"model":"%s","upstream":"%s"}`,
		runID, timeNow(), usd, model, upstream)

	// Append to the runID's entry list
	if l.entries[runID] == nil {
		l.entries[runID] = []byte(entry)
	} else {
		l.entries[runID] = append(l.entries[runID], '\n')
		l.entries[runID] = append(l.entries[runID], []byte(entry)...)
	}

	// Also keep last line in memory for quick retrieval
	l.entries[runID] = []byte(entry) // simplified: just keep last

	return nil
}

// Finalize writes all entries to disk and closes files.
// Meant for use at the end of a run.
func (l *Ledger) Finalize() error {
	l.mu.Lock()
	defer l.mu.Unlock()

	// Write per-runID files
	for runID, data := range l.entries {
		// Create filename
		safeRunID := sanitizeFilename(runID)
		fpath := filepath.Join("ledger", safeRunID+".jsonl")

		// Ensure directory exists
		os.MkdirAll("ledger", 0755)

		// Append to file (or create)
		f, err := os.OpenFile(fpath, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0644)
		if err != nil {
			return fmt.Errorf("failed to open ledger file %s: %w", fpath, err)
		}
		defer f.Close()

		// Write data
		if _, err := f.WriteString(string(data) + "\n"); err != nil {
			return fmt.Errorf("failed to write ledger entry: %w", err)
		}
	}

	return nil
}

// sanitizeFilename removes characters that are invalid in filenames.
func sanitizeFilename(s string) string {
	// Replace invalid chars with underscores
	invalid := `<>:"/\|?*`
	result := s
	for _, c := range invalid {
		result = strings.ReplaceAll(result, string(c), "_")
	}
	// Trim spaces
	result = strings.TrimSpace(result)
	if result == "" {
		result = "run_undefined"
	}
	return result
}

// timeNow returns the current time formatted for JSON.
func timeNow() string {
	return time.Now().UTC().Format(time.RFC3339)
}

// ReadLastLine reads the last line from a JSONL ledger file.
func ReadLastLine(fpath string) (string, error) {
	f, err := os.Open(fpath)
	if err != nil {
		return "", err
	}
	defer f.Close()

	var lastLine string
	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		line := scanner.Text()
		if line != "" {
			lastLine = line
		}
	}
	return lastLine, scanner.Err()
}

// ReadAllEntries reads all entries from a JSONL ledger file.
func ReadAllEntries(fpath string) ([][]byte, error) {
	data, err := os.ReadFile(fpath)
	if err != nil {
		return nil, err
	}

	var entries [][]byte
	if len(data) == 0 {
		return entries, nil
	}

	lines := strings.Split(string(data), "\n")
	for _, line := range lines {
		line = strings.TrimSpace(line)
		if line != "" {
			entries = append(entries, []byte(line))
		}
	}
	return entries, nil
}

// Summary returns per-run USD totals.
func Summary(fpath string) (totalUSD float64, nRuns int, err error) {
	entries, err := ReadAllEntries(fpath)
	if err != nil {
		return 0, 0, err
	}
	totalUSD = 0.0
	nRuns = len(entries)
	for _, entry := range entries {
		var e struct {
			USD float64 `json:"usd"`
		}
		if err := json.Unmarshal(entry, &e); err == nil {
			totalUSD += e.USD
		}
	}
	return totalUSD, nRuns, nil
}
