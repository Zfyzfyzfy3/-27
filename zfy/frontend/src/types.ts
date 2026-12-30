export interface Recommendation {
  id: string;
  series: string;
  model: string;
  size: number;
  price: number;
  price_low?: number | null;
  tags: string[];
  reason: string;
}

export interface ChatResponse {
  answer: string;
  module: string;
  owner: string;
  session_id: string;
  recommendations: Recommendation[];
  sources: string[];
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  recommendations?: Recommendation[];
  sources?: string[];
}
