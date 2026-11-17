export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  isStreaming?: boolean;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ConversationWithMessages {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: Array<{
    id: string;
    role: 'user' | 'assistant';
    content: string;
    created_at: string;
  }>;
}

export interface MemoryItem {
  id: string;
  conversation_id: string;
  conversation_title: string;
  kind: 'fact' | 'exchange' | 'summary';
  content: string;
  topics: string;
  source_message_ids: string;
  created_at: string;
}

export interface TranscriptionResponse {
  text: string;
  language: string;
  segments?: Array<{
    start: number;
    end: number;
    text: string;
  }>;
}

export interface HealthStatus {
  status: string;
  ollama: {
    available: boolean;
    detail?: string;
    latency_ms?: number;
  };
  stt: {
    available: boolean;
    detail?: string;
    latency_ms?: number;
  };
  tts: {
    available: boolean;
    detail?: string;
    latency_ms?: number;
  };
}

export interface AppSettings {
  apiBaseUrl: string;
  autoPlayResponses: boolean;
  showTimestamps: boolean;
  theme: 'light' | 'dark' | 'system';
}

export type RecordingState = 'idle' | 'recording' | 'processing';
export type PlaybackState = 'idle' | 'playing' | 'paused';
