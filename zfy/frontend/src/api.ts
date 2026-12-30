import type { ChatResponse } from './types';

const API = '/api/presale/chat';

export async function sendChat(sessionId: string, message: string): Promise<ChatResponse> {
  const resp = await fetch(API, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, message }),
  });
  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status}`);
  }
  return resp.json();
}
