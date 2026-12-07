package budget

import (
	"sync"
	"sync/atomic"
)

// Tracker enforces USD budget limits for eval proxy requests.
// Maintains both a running spent (atomic) and a mutex-protected reserved pool.
type Tracker struct {
	spentUSD    atomic.Float64
	mu          sync.Mutex
	reservedUSD float64
	capUSD      float64
}

// NewTracker creates a tracker with the given cap in USD.
func NewTracker(capUSD float64) *Tracker {
	return &Tracker{capUSD: capUSD}
}

// SpendAtomically attempts to reserve budget. Returns true if allowed.
// The spent counter is incremented only on successful reservation.
func (t *Tracker) SpendAtomically(amountUSD float64) bool {
	if amountUSD <= 0 {
		return true
	}
	for {
		spent := t.spentUSD.Load()
		reserved := t.reservedUSD
		total := spent + reserved + amountUSD
		if total > t.capUSD {
			return false
		}
		// Atomically update reserved via Compare-and-Swap on the mutex-protected field
		// since atomic.Float64 doesn't support reserved tracking directly.
		t.mu.Lock()
		// Re-check after acquiring lock to avoid race with other goroutines
		spent = t.spentUSD.Load()
		reserved = t.reservedUSD
		total = spent + reserved + amountUSD
		if total > t.capUSD {
			t.mu.Unlock()
			return false
		}
		t.reservedUSD = reserved + amountUSD
		t.mu.Unlock()
		t.spentUSD.Store(spent + amountUSD) // logical spent for monitoring only
		return true
	}
}

// ReleaseReservation releases a previous budget reservation.
// Meant for use on error / fallback paths.
func (t *Tracker) ReleaseReservation(amountUSD float64) {
	if amountUSD <= 0 {
		return
	}
	t.mu.Lock()
	t.reservedUSD = maxFloat(t.reservedUSD - amountUSD, 0.0)
	t.mu.Unlock()
}

// ReconcileActual records actual usage from an upstream response.
// Calling this withdraws the reserved amount and adds the actual to spent.
func (t *Tracker) ReconcileActual(actualUSD float64) {
	if actualUSD < 0 {
		actualUSD = 0
	}
	t.mu.Lock()
	prevReserved := t.reservedUSD
	t.reservedUSD = maxFloat(t.reservedUSD-actualUSD, 0.0)
	// Add the delta (actual - previous reservation) to spent
	delta := actualUSD - prevReserved
	t.spentUSD.Store(maxFloat(t.spentUSD.Load()+delta, 0.0))
	t.mu.Unlock()
}

// Cap returns the current budget cap in USD.
func (t *Tracker) Cap() float64 {
	return t.capUSD
}

// Spent returns the total USD spent so far (logical, includes reserved portion).
func (t *Tracker) Spent() float64 {
	return t.spentUSD.Load()
}

// Reserved returns the currently reserved but not yet reconciled amount.
func (t *Tracker) Reserved() float64 {
	t.mu.Lock()
	defer t.mu.Unlock()
	return t.reservedUSD
}

// Remaining returns the remaining budget in USD.
func (t *Tracker) Remaining() float64 {
	return maxFloat(t.capUSD - t.spentUSD.Load(), 0.0)
}

// PctUsed returns the percentage of budget used (0.0 - 1.0).
func (t *Tracker) PctUsed() float64 {
	cap := t.capUSD
	if cap <= 0 {
		return 0.0
	}
	return minFloat(t.spentUSD.Load() / cap, 1.0)
}

func maxFloat(a, b float64) float64 {
	if a > b {
		return a
	}
	return b
}

func minFloat(a, b float64) float64 {
	if a < b {
		return a
	}
	return b
}
