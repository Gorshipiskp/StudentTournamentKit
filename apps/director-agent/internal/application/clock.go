package application

import (
	"sort"
	"sync"
	"time"
)

// Clock schedules delayed work. Tests inject ManualClock so CI does not sleep 280 ms.
type Clock interface {
	AfterFunc(d time.Duration, fn func()) (stop func())
}

// RealClock uses the process clock.
type RealClock struct{}

func (RealClock) AfterFunc(d time.Duration, fn func()) func() {
	t := time.AfterFunc(d, fn)
	return func() { t.Stop() }
}

type manualTimer struct {
	at      time.Duration
	fn      func()
	stopped bool
}

// ManualClock fires timers only on Advance. For unit tests.
type ManualClock struct {
	mu     sync.Mutex
	now    time.Duration
	timers []*manualTimer
}

func (c *ManualClock) AfterFunc(d time.Duration, fn func()) func() {
	c.mu.Lock()
	defer c.mu.Unlock()
	t := &manualTimer{at: c.now + d, fn: fn}
	c.timers = append(c.timers, t)
	return func() {
		c.mu.Lock()
		t.stopped = true
		c.mu.Unlock()
	}
}

// Advance moves virtual time and runs due timers (in due order).
func (c *ManualClock) Advance(d time.Duration) {
	c.mu.Lock()
	c.now += d
	now := c.now
	var due []*manualTimer
	live := c.timers[:0]
	for _, t := range c.timers {
		if t.stopped {
			continue
		}
		if t.at <= now {
			due = append(due, t)
			continue
		}
		live = append(live, t)
	}
	c.timers = live
	sort.Slice(due, func(i, j int) bool { return due[i].at < due[j].at })
	c.mu.Unlock()
	for _, t := range due {
		if t.stopped {
			continue
		}
		t.fn()
	}
}
