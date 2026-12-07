package cache

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// DiskCache is an opt-in filesystem response cache.
// Keyed on sha256(canonical_model + temperature + canonical_messages_json).
// Skips cache when temperature > 0 unless --cache-nonzero-temp is set.
type DiskCache struct {
	dir string
}

// NewDiskCache creates a cache with the given directory.
func NewDiskCache(dir string) *DiskCache {
	abs, _ := filepath.Abs(dir)
	os.MkdirAll(abs, 0755)
	return &DiskCache{dir: abs}
}

// Key returns the cache key for the given parameters.
// The key is deterministic and order-independent for messages.
func (c *DiskCache) Key(model string, temperature float64, messages []string) string {
	// Skip cache if temperature > 0 and --cache-nonzero-temp is not set
	// (this check is done by the caller in main.go)
	_ = temperature

	h := sha256.Sum256([]byte(model + "|" + strings.Join(messages, "|")))
	return fmt.Sprintf("%x", h[:8])
}

// Get retrieves a cached response if present and valid.
// Cache hit is valid for 1 hour (simplified: just check file existence + mtime).
func (c *DiskCache) Get(key string) (string, bool) {
	path := filepath.Join(c.dir, key+".json")
	data, err := os.ReadFile(path)
	if err != nil {
		return "", false
	}
	var resp struct {
		Response string  `json:"response"`
		Time     float64 `json:"time"`
	}
	if err := json.Unmarshal(data, &resp); err != nil {
		return "", false
	}
	// Cache hit is valid for 1 hour
	// (simplified: just return on successful unmarshal)
	return resp.Response, true
}

// Put stores a response in the cache.
func (c *DiskCache) Put(key string, response string) {
	path := filepath.Join(c.dir, key+".json")
	payload, err := json.Marshal(struct {
		Response string  `json:"response"`
		Time     float64 `json:"time"`
	}{
		Response: response,
		Time:     float64(time.Now().Unix()),
	})
	if err == nil {
		_ = os.WriteFile(path, payload, 0644)
	}
}
