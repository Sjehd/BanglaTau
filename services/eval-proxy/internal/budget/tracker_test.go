package budget

import (
	"math"
	"sync"
	"testing"
)

func almostEqual(a, b float64) bool {
	return math.Abs(a-b) < 1e-9
}

func TestTrackerConcurrentSpend(t *testing.T) {
	capUSD := 0.05 // 5 cent cap
	tr := NewTracker(capUSD)

	var wg sync.WaitGroup
	// 50 goroutines each trying to spend 0.001 (1 millidollar)
	nGoroutines := 50
	spendAmount := 0.001

	for i := 0; i < nGoroutines; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			ok := tr.SpendAtomically(spendAmount)
			if !ok {
				t.Log("goroutine rejected due to budget cap")
			}
		}()
	}
	wg.Wait()

	spent := tr.Spent()
	if spent > capUSD+1e-9 {
		t.Fatalf("overspend: spent=%.6f cap=%.6f", spent, capUSD)
	}
	t.Logf("concurrent spend test: final spent=%.6f cap=%.6f", spent, capUSD)
}

func TestTrackerReleaseReservation(t *testing.T) {
	tr := NewTracker(1.0)

	ok := tr.SpendAtomically(0.3)
	if !ok {
		t.Fatal("expected reservation to succeed")
	}
	if !almostEqual(tr.Reserved(), 0.3) {
		t.Fatalf("expected reserved=0.3 got %.6f", tr.Reserved())
	}

	tr.ReleaseReservation(0.1)
	if !almostEqual(tr.Reserved(), 0.2) {
		t.Fatalf("expected reserved=0.2 got %.6f", tr.Reserved())
	}
}

func TestTrackerReconcileActual(t *testing.T) {
	tr := NewTracker(1.0)

	ok := tr.SpendAtomically(0.25)
	if !ok {
		t.Fatal("expected reservation to succeed")
	}
	if !almostEqual(tr.Reserved(), 0.25) {
		t.Fatalf("expected reserved=0.25 got %.6f", tr.Reserved())
	}

	tr.ReconcileActual(0.10)
	if !almostEqual(tr.Reserved(), 0.0) {
		t.Fatalf("expected reserved=0 after reconcile got %.6f", tr.Reserved())
	}
	if !almostEqual(tr.Spent(), 0.10) {
		t.Fatalf("expected spent=0.10 after reconcile got %.6f", tr.Spent())
	}
}

func TestTrackerCapsAndRemaining(t *testing.T) {
	tr := NewTracker(10.0)

	if !almostEqual(tr.Remaining(), 10.0) {
		t.Fatalf("expected remaining=10 got %.6f", tr.Remaining())
	}
	if !almostEqual(tr.PctUsed(), 0.0) {
		t.Fatalf("expected pct_used=0 got %.6f", tr.PctUsed())
	}

	ok := tr.SpendAtomically(3.0)
	if !ok {
		t.Fatal("expected spend to succeed")
	}
	if !almostEqual(tr.Remaining(), 7.0) {
		t.Fatalf("expected remaining=7 got %.6f", tr.Remaining())
	}
	if !almostEqual(tr.PctUsed(), 0.3) {
		t.Fatalf("expected pct_used=0.3 got %.6f", tr.PctUsed())
	}

	ok = tr.SpendAtomically(8.0) // 3 + 8 = 11 > 10
	if ok {
		t.Fatal("expected spend to be rejected when over cap")
	}
	if !almostEqual(tr.Remaining(), 7.0) {
		t.Fatalf("remaining should not change on rejected spend got %.6f", tr.Remaining())
	}
}
