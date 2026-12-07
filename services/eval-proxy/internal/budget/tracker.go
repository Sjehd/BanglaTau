package budget

import "sync"

// Tracker enforces USD budget limits for eval proxy requests.
type Tracker struct {
	mu          sync.Mutex
	spentUSD    float64
	reservedUSD float64
	capUSD      float64
}

// NewTracker creates a tracker with the given cap in USD.
func NewTracker(capUSD float64) *Tracker {
	return &Tracker{capUSD: capUSD}
}

// SpendAtomically attempts to reserve budget. Returns true if allowed.
func (t *Tracker) SpendAtomically(amountUSD float64) bool {
	if amountUSD <= 0 {
		return true
	}
	t.mu.Lock()
	defer t.mu.Unlock()
	if t.spentUSD+t.reservedUSD+amountUSD > t.capUSD {
		return false
	}
	t.reservedUSD += amountUSD
	return true
}

// ReleaseReservation releases a previous budget reservation.
func (t *Tracker) ReleaseReservation(amountUSD float64) {
	if amountUSD <= 0 {
		return
	}
	t.mu.Lock()
	defer t.mu.Unlock()
	t.reservedUSD -= amountUSD
	if t.reservedUSD < 0 {
		t.reservedUSD = 0
	}
}

// ReconcileActual records actual usage from an upstream response.
// It settles the current reservation against the actual cost.
func (t *Tracker) ReconcileActual(actualUSD float64) {
	if actualUSD < 0 {
		actualUSD = 0
	}
	t.mu.Lock()
	defer t.mu.Unlock()
	// Settle reservation: clear reserved, add actual to spent.
	t.reservedUSD = 0
	t.spentUSD += actualUSD
	if t.spentUSD < 0 {
		t.spentUSD = 0
	}
}

// Cap returns the current budget cap in USD.
func (t *Tracker) Cap() float64 {
	t.mu.Lock()
	defer t.mu.Unlock()
	return t.capUSD
}

// Spent returns the total USD spent so far.
func (t *Tracker) Spent() float64 {
	t.mu.Lock()
	defer t.mu.Unlock()
	return t.spentUSD
}

// Reserved returns the currently reserved but not yet reconciled amount.
func (t *Tracker) Reserved() float64 {
	t.mu.Lock()
	defer t.mu.Unlock()
	return t.reservedUSD
}

// Remaining returns the remaining budget in USD.
func (t *Tracker) Remaining() float64 {
	t.mu.Lock()
	defer t.mu.Unlock()
	rem := t.capUSD - (t.spentUSD + t.reservedUSD)
	if rem < 0 {
		return 0
	}
	return rem
}

// PctUsed returns the percentage of budget used (0.0 - 1.0).
func (t *Tracker) PctUsed() float64 {
	t.mu.Lock()
	defer t.mu.Unlock()
	if t.capUSD <= 0 {
		return 0
	}
	p := (t.spentUSD + t.reservedUSD) / t.capUSD
	if p < 0 {
		return 0
	}
	if p > 1 {
		return 1
	}
	return p
}
