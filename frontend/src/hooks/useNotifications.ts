import { useEffect, useRef, useState, useCallback } from 'react';

interface Notification {
  type: string;
  data: Record<string, unknown>;
}

export function useNotifications() {
  const ws = useRef<WebSocket | null>(null);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [connected, setConnected] = useState(false);

  const connect = useCallback(() => {
    const token = localStorage.getItem('access_token');
    if (!token) return;

    const wsBase = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8008')
      .replace('http://', 'ws://')
      .replace('https://', 'wss://');

    const socket = new WebSocket(`${wsBase}/ws?token=${token}`);

    socket.onopen = () => setConnected(true);

    socket.onmessage = (event) => {
      const msg = JSON.parse(event.data) as Notification;
      setNotifications((prev) => [msg, ...prev].slice(0, 50));
      setUnreadCount((c) => c + 1);
    };

    socket.onclose = () => {
      setConnected(false);
      // Reconnect after 3 seconds
      setTimeout(connect, 3000);
    };

    socket.onerror = () => socket.close();

    // Send ping every 30s to keep ALB connection alive
    const ping = setInterval(() => {
      if (socket.readyState === WebSocket.OPEN) socket.send('ping');
    }, 30_000);

    ws.current = socket;
    return () => { clearInterval(ping); socket.close(); };
  }, []);

  useEffect(() => {
    const cleanup = connect();
    return cleanup;
  }, [connect]);

  const markRead = useCallback(() => setUnreadCount(0), []);

  return { notifications, unreadCount, connected, markRead };
}
