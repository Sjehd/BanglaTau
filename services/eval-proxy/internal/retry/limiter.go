package retry

import (
	"math/rand"
	"sync"
	"time"
)

// Limiter implements a token-bucket RPM rate limiter with jittered exponential backoff.
type Limiter struct {
	mu            sync.Mutex
	tokens        int      // current token count
	ratePerMinute int      // refill rate in tokens per minute
	interval      time.Duration
	lastRefill    time.Time
	maxConcurrent int      // max concurrent requests allowed
	semaphore     chan struct{}
}

// NewLimiter creates a limiter with the given RPM rate and optional max concurrency.
func NewLimiter(rpm int, maxConcurrent int) *Limiter {
	now := time.Now()
	return &Limiter{
		tokens:        rpm,        // start full
		ratePerMinute: rpm,
		interval:      time.Minute,
		lastRefill:    now,
		maxConcurrent: maxConcurrent,
		semaphore:     make(chan struct{}, maxConcurrent),
	}
}

// Allow attempts to acquire a token. Returns true if allowed.
// Must be called under the mutex or after a prior AcquireRelease cycle.
func (l *Limiter) Allow() bool {
	l.mu.Lock()
	defer l.mu.Unlock()

	now := time.Now()
	elapsed := now.Sub(l.lastRefill)
	added := int(elapsed.Seconds() / l.interval.Seconds() * float64(l.ratePerMinute))
	if added > 0 {
		l.tokens = min(l.tokens+added, l.ratePerMinute)
		l.lastRefill = now
	}
	if l.tokens > 0 {
		l.tokens--
		l.semaphore <- struct{}{}
		return true
	}
	return false
}

// Release decrements the semaphore, allowing another request through.
func (l *Limiter) Release() {
	l.mu.Lock()
	defer l.mu.Unlock()
	select {
	case <-l.semaphore:
	default:
	}
}

// Acquire blocks until a slot is available, then returns a token.
// Meant for coarse-grained concurrency control.
func (l *Limiter) Acquire() {
	l.semaphore <- struct{}{}
}

// ReleaseSlot releases a previously acquired slot.
func (l *Limiter) ReleaseSlot() {
	select {
	case <-l.semaphore:
	default:
	}
}

// currentTokens returns the current token count (for debugging/observation).
func (l *Limiter) CurrentTokens() int {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.tokens
}

// min returns the smaller of two integers.
func min(a, b int) int {
	if a < b {
		return a
	}
	return b
}

// maxConcurrentAllowed returns the max concurrent allowed.
func (l *Limiter) MaxConcurrentAllowed() int {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.maxConcurrent
}

// AllowWithJitter attempts to allow with a small random jitter to avoid thundering herd.
func (l *Limiter) AllowWithJitter() bool {
	l.mu.Lock()
	defer l.mu.Unlock()

	now := time.Now()
	elapsed := now.Sub(l.lastRefill)
	added := int(elapsed.Seconds() / l.interval.Seconds() * float64(l.ratePerMinute))
	if added > 0 {
		l.tokens = min(l.tokens+added, l.ratePerMinute)
		l.lastRefill = now
	}

	// Add jitter: occasionally skip a token to spread requests
	if l.tokens > 0 && rand.Intn(10) > 7 { // ~30% chance to skip
		l.tokens-- // skip it
		return false
	}

	if l.tokens > 0 {
		l.tokens--
		l.semaphore <- struct{}{}
		return true
	}
	return false
}
