package budget

import (
	"sync"
	"testing"
)

func TestTrackerConcurrentSpend(t *testing.T) {
	cap := 0.05 // 5 cent cap
	t := NewTracker(cap)

	var wg sync.WaitGroup
	// 50 goroutines each trying to spend 0.001 (1 millidollar)
	nGoroutines := 50
	spendAmount := 0.001

	for i := 0; i < nGoroutines; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			ok := t.SpendAtomically(spendAmount)
			if !ok {
				t.Log("goroutine rejected due to budget cap")
			}
		}()
	}
	wg.Wait()

	spent := t.Spent()
	if spent > cap {
		t.Fatalf("overspend: spent=%.6f cap=%.6f", spent, cap)
	}
	// Verify that total attempted = nGoroutines * spendAmount = 0.05 = cap
	// Some may have been rejected, so spent <= cap is the assertion
	t.Logf("concurrent spend test: final spent=%.6f cap=%.6f", spent, cap)
}

func TestTrackerReleaseReservation(t *testing.T) {
	t := NewTracker(1.0)

	// Reserve 0.3
	ok := t.SpendAtomically(0.3)
	if !ok {
		t.Fatal("expected reservation to succeed")
	}
	if t.Reserved() != 0.3 {
		t.Fatalf("expected reserved=0.3 got %.6f", t.Reserved())
	}

	// Release 0.1
	t.ReleaseReservation(0.1)
	if t.Reserved() != 0.2 {
		t.Fatalf("expected reserved=0.2 got %.6f", t.Reserved())
	}
}

func TestTrackerReconcileActual(t *testing.T) {
	t := NewTracker(1.0)

	// Reserve 0.25
	ok := t.SpendAtomically(0.25)
	if !ok {
		t.Fatal("expected reservation to succeed")
	}
	if t.Reserved() != 0.25 {
		t.Fatalf("expected reserved=0.25 got %.6f", t.Reserved())
	}

	// Reconcile actual 0.10
	t.ReconcileActual(0.10)
	// reserved should be 0, spent should be 0.10
	if t.Reserved() != 0.0 {
		t.Fatalf("expected reserved=0 after reconcile got %.6f", t.Reserved())
	}
	if t.Spent() != 0.10 {
		t.Fatalf("expected spent=0.10 after reconcile got %.6f", t.Spent())
	}
}

func TestTrackerCapsAndRemaining(t *testing.T) {
	t := NewTracker(10.0)

	// Initially remaining = cap
	if t.Remaining() != 10.0 {
		t.Fatalf("expected remaining=10 got %.6f", t.Remaining())
	}
	if t.PctUsed() != 0.0 {
		t.Fatalf("expected pct_used=0 got %.6f", t.PctUsed())
	}

	// Spend 3.0
	ok := t.SpendAtomically(3.0)
	if !ok {
		t.Fatal("expected spend to succeed")
	}
	if t.Remaining() != 7.0 {
		t.Fatalf("expected remaining=7 got %.6f", t.Remaining())
	}
	if t.PctUsed() != 0.3 {
		t.Fatalf("expected pct_used=0.3 got %.6f", t.PctUsed())
	}

	// Try to spend more than cap
	ok = t.SpendAtomically(8.0) // 3 + 8 = 11 > 10
	if ok {
		t.Fatal("expected spend to be rejected when over cap")
	}
	if t.Remaining() != 7.0 {
		t.Fatalf("remaining should not change on rejected spend got %.6f", t.Remaining())
	}
}
