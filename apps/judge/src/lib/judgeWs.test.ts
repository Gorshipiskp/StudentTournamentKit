import { afterEach, describe, expect, it, vi } from 'vitest';
import { connectJudgeWs } from './judgeWs';

type Listener = (ev?: { data?: string }) => void;

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  url: string;
  readyState = 0;
  private listeners = new Map<string, Listener[]>();

  constructor(url: string) {
    this.url = url;
    MockWebSocket.instances.push(this);
  }

  addEventListener(type: string, fn: Listener) {
    const list = this.listeners.get(type) ?? [];
    list.push(fn);
    this.listeners.set(type, list);
  }

  close() {
    this.readyState = 3;
    this.emit('close');
  }

  emit(type: string, ev: { data?: string } = {}) {
    for (const fn of this.listeners.get(type) ?? []) fn(ev);
  }
}

describe('connectJudgeWs', () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    MockWebSocket.instances = [];
  });

  it('does not reconnect after the page closes the socket', () => {
    vi.useFakeTimers();
    vi.stubGlobal('window', { location: { protocol: 'http:', host: 'judge.test' } });
    vi.stubGlobal('WebSocket', MockWebSocket);
    const session = connectJudgeWs('m1', 'tok', { onStatus: () => {} });
    expect(MockWebSocket.instances).toHaveLength(1);
    session.close();
    vi.advanceTimersByTime(20_000);
    expect(MockWebSocket.instances).toHaveLength(1);
  });

  it('ignores close from the previous socket after reconnect', () => {
    vi.useFakeTimers();
    vi.stubGlobal('window', { location: { protocol: 'http:', host: 'judge.test' } });
    vi.stubGlobal('WebSocket', MockWebSocket);
    connectJudgeWs('m1', 'tok', { onStatus: () => {} });
    const first = MockWebSocket.instances[0];
    first.emit('close');
    vi.advanceTimersByTime(500);
    expect(MockWebSocket.instances).toHaveLength(2);
    first.emit('close');
    vi.advanceTimersByTime(16_000);
    expect(MockWebSocket.instances).toHaveLength(2);
  });
});
