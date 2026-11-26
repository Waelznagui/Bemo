import { useEffect, useRef, useState } from 'react';
import { LiveState } from '../types';

const DEFAULT_STATE: LiveState = {
  session_active: false,
  subject: null,
  subject_color: '#3b82f6',
  fatigue_level: 'None',
  fatigue_score: 0,
  current_state: 'normal',
  time_remaining_sec: 0,
  total_elapsed_sec: 0,
  breaks_taken: 0,
  pomodoro_duration_min: 25,
  break_duration_min: 5,
  break_remaining_sec: 0,
  is_break: false,
  session_id: null,
};

export function useLiveState() {
  const [state, setState] = useState<LiveState>(DEFAULT_STATE);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const retryRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    let destroyed = false;

    function connect() {
      if (destroyed) return;

      const ws = new WebSocket(`ws://${window.location.hostname}:8000/ws/live`);
      wsRef.current = ws;

      ws.onopen = () => setConnected(true);

      ws.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data) as LiveState;
          setState(data);
        } catch { /* ignore malformed frames */ }
      };

      ws.onclose = () => {
        setConnected(false);
        if (!destroyed) {
          retryRef.current = setTimeout(connect, 3000);
        }
      };

      ws.onerror = () => ws.close();
    }

    connect();

    return () => {
      destroyed = true;
      if (retryRef.current) clearTimeout(retryRef.current);
      wsRef.current?.close();
    };
  }, []);

  return { liveState: state, connected };
}
