import type {
  Conversation,
  ConversationWithMessages,
  MemoryItem,
  TranscriptionResponse,
  HealthStatus,
} from '../types';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

export class ApiError extends Error {
  status?: number;
  data?: unknown;

  constructor(message: string, status?: number, data?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const text = await response.text();
    let errorData: unknown;
    try {
      errorData = JSON.parse(text);
    } catch {
      errorData = text;
    }

    let detailMsg = '';
    if (typeof errorData === 'object' && errorData !== null && 'detail' in errorData) {
      const detail = (errorData as { detail: unknown }).detail;
      if (typeof detail === 'string') {
        detailMsg = detail;
      } else if (Array.isArray(detail)) {
        detailMsg = detail
          .map((item) => {
            if (typeof item === 'object' && item !== null && 'msg' in item) {
              const loc = (item as { loc?: (string | number)[] }).loc?.join('.') || '';
              return `${loc ? `${loc}: ` : ''}${(item as { msg: string }).msg}`;
            }
            return JSON.stringify(item);
          })
          .join(', ');
      } else {
        detailMsg = JSON.stringify(detail);
      }
    }

    const message = detailMsg
      ? `API request failed: ${detailMsg}`
      : `API request failed: ${response.statusText || response.status}`;

    throw new ApiError(
      message,
      response.status,
      errorData
    );
  }
  return response.json();
}

export const api = {
  // Health check
  async checkHealth(): Promise<HealthStatus> {
    const response = await fetch(`${API_BASE_URL}/api/health`);
    return handleResponse(response);
  },

  // Chat with SSE streaming
  async *streamChat(
    message: string,
    conversationId?: string,
    model?: string,
    think?: boolean,
    signal?: AbortSignal,
    provider?: string,
    apiKey?: string
  ): AsyncGenerator<string, void, unknown> {
    const requestBody = {
      message,
      conversation_id: conversationId || null,
      ...(model && { model }),
      think: think ?? true, // Explicitly include think, default to true if undefined
      ...(provider && { provider }),
      ...(apiKey && { api_key: apiKey }),
    };

    console.log('[Maya API] Request body:', requestBody);

    const response = await fetch(`${API_BASE_URL}/api/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(requestBody),
      signal, // Add AbortSignal support
    });

    if (!response.ok) {
      throw new ApiError(
        `Chat request failed: ${response.statusText}`,
        response.status
      );
    }

    const reader = response.body?.getReader();
    const decoder = new TextDecoder();

    if (!reader) {
      throw new ApiError('Response body is null');
    }

    try {
      while (true) {
        // Check if aborted before read
        if (signal?.aborted) {
          reader.cancel();
          throw new DOMException('Stream aborted', 'AbortError');
        }

        const { done, value } = await reader.read();

        // Check if aborted after read (catches abort during read wait)
        if (signal?.aborted) {
          reader.cancel();
          throw new DOMException('Stream aborted', 'AbortError');
        }

        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');

        for (const line of lines) {
          // Check if aborted during chunk processing
          if (signal?.aborted) {
            reader.cancel();
            throw new DOMException('Stream aborted', 'AbortError');
          }

          if (line.startsWith('data: ')) {
            const data = line.slice(6);
            if (data === '[DONE]') {
              return;
            }
            try {
              const parsed = JSON.parse(data);
              if (parsed.token) {
                yield parsed.token;
              } else if (parsed.conversation_id) {
                // Conversation ID sent at the end
                yield `__CONVERSATION_ID__:${parsed.conversation_id}`;
              }
            } catch (e) {
              console.warn('Failed to parse SSE data:', data);
            }
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  },

  // Transcribe audio
  async transcribeAudio(audioBlob: Blob): Promise<TranscriptionResponse> {
    const formData = new FormData();
    formData.append('audio', audioBlob, 'audio.webm');
    formData.append('file', audioBlob, 'audio.webm');

    const response = await fetch(`${API_BASE_URL}/api/voice/transcribe`, {
      method: 'POST',
      body: formData,
    });

    return handleResponse(response);
  },

  // Text to speech
  async speak(text: string, voice?: string): Promise<Blob> {
    const response = await fetch(`${API_BASE_URL}/api/voice/speak`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        text,
        voice: voice || 'en_US-lessac-medium',
      }),
    });

    if (!response.ok) {
      throw new ApiError(
        `TTS request failed: ${response.statusText}`,
        response.status
      );
    }

    return response.blob();
  },

  // Get all conversations
  async getConversations(): Promise<Conversation[]> {
    const response = await fetch(`${API_BASE_URL}/api/conversations`);
    return handleResponse(response);
  },

  // Get conversation with messages
  async getConversation(id: string): Promise<ConversationWithMessages> {
    const response = await fetch(`${API_BASE_URL}/api/conversations/${id}`);
    return handleResponse(response);
  },

  // Delete conversation
  async deleteConversation(id: string): Promise<void> {
    const response = await fetch(`${API_BASE_URL}/api/conversations/${id}`, {
      method: 'DELETE',
    });
    if (!response.ok) {
      throw new ApiError(
        `Failed to delete conversation: ${response.statusText}`,
        response.status
      );
    }
  },

  // Persistent memory controls
  async getMemories(): Promise<MemoryItem[]> {
    const response = await fetch(`${API_BASE_URL}/api/memories`);
    return handleResponse(response);
  },

  async deleteMemory(id: string): Promise<void> {
    const response = await fetch(`${API_BASE_URL}/api/memories/${id}`, {
      method: 'DELETE',
    });
    if (!response.ok) {
      throw new ApiError(`Failed to delete memory: ${response.statusText}`, response.status);
    }
  },

  async clearMemories(): Promise<void> {
    const response = await fetch(`${API_BASE_URL}/api/memories`, { method: 'DELETE' });
    if (!response.ok) {
      throw new ApiError(`Failed to clear memories: ${response.statusText}`, response.status);
    }
  },
};
