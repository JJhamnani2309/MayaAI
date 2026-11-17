import { useState, useEffect, useRef, useCallback } from 'react';
import { List } from '@phosphor-icons/react';
import { Sidebar, type ApiConfig } from './components/Sidebar';
import { ChatMessage } from './components/ChatMessage';
import { InputArea } from './components/InputArea';
import { useAudioRecorder } from './hooks/useAudioRecorder';
import { useAudioPlayer } from './hooks/useAudioPlayer';
import { api } from './services/api';
import type { Message } from './types';

function createClientMessageId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversationListVersion, setConversationListVersion] = useState(0);
  const [isStreaming, setIsStreaming] = useState(false);
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [autoPlay] = useState(true);
  const [selectedModel, setSelectedModel] = useState('qwen3.5:4b');
  // Load apiConfig from localStorage
  const [apiConfig, setApiConfig] = useState<ApiConfig>(() => {
    try {
      const saved = localStorage.getItem('maya_api_config');
      if (saved) {
        const parsed = JSON.parse(saved);
        console.log('[Maya] Loaded API config from localStorage:', parsed);
        return parsed;
      }
    } catch (error) {
      console.error('[Maya] Failed to load API config:', error);
    }
    return { useCloudApi: false, apiKeys: [] };
  });

  // Save apiConfig to localStorage whenever it changes
  useEffect(() => {
    try {
      localStorage.setItem('maya_api_config', JSON.stringify(apiConfig));
      console.log('[Maya] Saved API config to localStorage:', apiConfig);
    } catch (error) {
      console.error('[Maya] Failed to save API config:', error);
    }
  }, [apiConfig]);
  const [error, setError] = useState<string | null>(null);
  const [streamController, setStreamController] = useState<AbortController | null>(null);
  const [thinkEnabled, setThinkEnabled] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  const recorder = useAudioRecorder();
  const player = useAudioPlayer();

  // Auto-scroll to bottom when new messages arrive
  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  // Load health status on mount
  useEffect(() => {
    setError(null);
    api.checkHealth().catch((err) => {
      console.error('Health check failed:', err);
      setError('Unable to connect to backend. Please ensure the backend server is running.');
    });
  }, []);

  // Handle recording start
  const handleStartRecording = async () => {
    setError(null);
    try {
      await recorder.startRecording();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start recording');
    }
  };

  // Handle recording stop and transcription
  const handleStopRecording = async () => {
    try {
      const audioBlob = await recorder.stopRecording();

      // Add processing state
      recorder.cancelRecording(); // Reset recorder state
      const processingMsg: Message = {
        id: createClientMessageId(),
        role: 'user',
        content: '',
        timestamp: new Date(),
        isStreaming: true,
      };
      setMessages((prev) => [...prev, processingMsg]);

      // Transcribe
      const transcription = await api.transcribeAudio(audioBlob);

      // Update with transcribed text
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === processingMsg.id
            ? { ...msg, content: transcription.text, isStreaming: false }
            : msg
        )
      );

      // Send to LLM (voice input)
      await handleSendMessage(transcription.text, 'voice');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to process audio');
      // Remove the processing message on error
      setMessages((prev) => prev.filter((msg) => msg.content !== ''));
    }
  };

  // Handle sending message to LLM with streaming
  const handleSendMessage = async (text: string, inputSource: 'text' | 'voice' = 'text') => {
    if (!text.trim() || isStreaming) return;

    setError(null);
    setIsStreaming(true);

    // Create abort controller for stopping stream
    const controller = new AbortController();
    setStreamController(controller);

    // Add assistant message placeholder
    const assistantMsg: Message = {
      id: createClientMessageId(),
      role: 'assistant',
      content: '',
      timestamp: new Date(),
      isStreaming: true,
    };
    setMessages((prev) => [...prev, assistantMsg]);

    // Declare outside try block so accessible in catch
    let fullResponse = '';
    let newConversationId = conversationId;

    try {

      // Determine which model and provider to use
      const modelToUse = apiConfig.useCloudApi && apiConfig.selectedModel
        ? apiConfig.selectedModel
        : selectedModel;

      // Get provider and API key if using cloud API
      let provider: string | undefined;
      let apiKey: string | undefined;

      if (apiConfig.useCloudApi && apiConfig.selectedApiKeyId) {
        const selectedApiKey = apiConfig.apiKeys.find(k => k.id === apiConfig.selectedApiKeyId);
        if (selectedApiKey) {
          provider = selectedApiKey.provider;
          apiKey = selectedApiKey.apiKey;
        }
      }

      // Debug logging
      console.log('[Maya] Sending message:', {
        model: modelToUse,
        provider: provider || 'ollama',
        think: thinkEnabled,
        cloudApiEnabled: apiConfig.useCloudApi,
        message: text.substring(0, 50) + '...'
      });

      // Stream tokens
      for await (const token of api.streamChat(
        text,
        conversationId || undefined,
        modelToUse,
        thinkEnabled,
        controller.signal,
        provider,
        apiKey
      )) {
        // Check if stream was aborted
        if (controller.signal.aborted) {
          break;
        }

        if (token.startsWith('__CONVERSATION_ID__:')) {
          newConversationId = token.replace('__CONVERSATION_ID__:', '');
          setConversationId(newConversationId);
        } else {
          fullResponse += token;
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantMsg.id ? { ...msg, content: fullResponse } : msg
            )
          );
        }
      }

      // Mark streaming as complete
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === assistantMsg.id ? { ...msg, isStreaming: false } : msg
        )
      );

      // Generate and play audio only for voice input (respects autoPlay setting)
      // Text input never triggers TTS, regardless of autoPlay
      if (inputSource === 'voice' && autoPlay && fullResponse && !controller.signal.aborted) {
        try {
          const audioBlob = await api.speak(fullResponse);
          await player.play(audioBlob);
        } catch (err) {
          console.error('TTS error:', err);
          // Don't show error to user, TTS is optional
        }
      }
    } catch (err) {
      // Check if it's an abort error
      const isAborted = controller.signal.aborted ||
                       (err instanceof DOMException && err.name === 'AbortError');

      if (isAborted) {
        // Stream was stopped by user, save partial response and mark complete
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === assistantMsg.id
              ? { ...msg, content: fullResponse, isStreaming: false }
              : msg
          )
        );
        console.log('[Maya] Stream stopped by user. Partial response:', fullResponse.substring(0, 100));

        // If we have partial content, save it to conversation
        if (fullResponse.trim()) {
          // Note: This won't save to DB since we didn't complete the stream,
          // but the message is visible in the UI with whatever was generated
        }
      } else {
        setError(err instanceof Error ? err.message : 'Failed to get response');
        // Remove the assistant message on error
        setMessages((prev) => prev.filter((msg) => msg.id !== assistantMsg.id));
      }
    } finally {
      setIsStreaming(false);
      setStreamController(null);
      setConversationListVersion((version) => version + 1);
    }
  };

  // Handle stopping the stream
  const handleStopStream = () => {
    console.log('[Maya] Stop button clicked, aborting stream...');
    if (streamController) {
      streamController.abort();
      setStreamController(null);
      console.log('[Maya] Stream abort signal sent');
    } else {
      console.warn('[Maya] No active stream controller to abort');
    }
  };

  // Handle new conversation
  const handleNewConversation = () => {
    setMessages([]);
    setConversationId(null);
    setError(null);
    player.stop();
    handleStopStream();
  };

  // Handle selecting a conversation
  const handleSelectConversation = async (id: string) => {
    try {
      const conversation = await api.getConversation(id);
      setConversationId(id);

      // Convert backend messages to frontend format
      const formattedMessages: Message[] = conversation.messages.map((msg) => ({
        id: msg.id.toString(),
        role: msg.role as 'user' | 'assistant',
        content: msg.content,
        timestamp: new Date(msg.created_at),
        isStreaming: false,
      }));

      setMessages(formattedMessages);
      setError(null);
      player.stop();
      handleStopStream();
      setIsSidebarOpen(false); // Close sidebar on mobile after selection
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load conversation');
    }
  };

  // Handle text input from input box
  const handleTextInput = async (text: string) => {
    if (!text.trim() || isStreaming) return;

    // Add user message
    const userMsg: Message = {
      id: createClientMessageId(),
      role: 'user',
      content: text,
      timestamp: new Date(),
      isStreaming: false,
    };
    setMessages((prev) => [...prev, userMsg]);

    // Send to LLM (text input)
    await handleSendMessage(text, 'text');
  };

  // Determine if inputs should be disabled
  const isInputDisabled = isStreaming || player.state === 'playing';

  return (
    <div className="flex h-screen bg-background">
      {/* Sidebar */}
      <Sidebar
        isOpen={isSidebarOpen}
        onClose={() => setIsSidebarOpen(false)}
        onNewConversation={handleNewConversation}
        currentConversationId={conversationId}
        onSelectConversation={handleSelectConversation}
        selectedModel={selectedModel}
        onModelChange={setSelectedModel}
        apiConfig={apiConfig}
        onApiConfigChange={setApiConfig}
        refreshToken={conversationListVersion}
      />

      {/* Main Content */}
      <div className="flex-1 flex flex-col lg:ml-[260px]">
        {/* Mobile Header */}
        <div className="lg:hidden flex items-center gap-3 p-4 border-b border-white/10">
          <button
            onClick={() => setIsSidebarOpen(true)}
            className="p-2 hover:bg-white/5 rounded-lg transition-colors"
            aria-label="Open sidebar"
          >
            <List size={24} weight="bold" className="text-white" />
          </button>
          <h1 className="text-lg font-bold text-white" style={{ fontFamily: 'Space Grotesk, system-ui, sans-serif' }}>
            Maya
          </h1>
        </div>

        {/* Messages Area */}
        <main className="flex-1 overflow-y-auto">
          <div className="max-w-4xl mx-auto w-full">
            {messages.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-full min-h-[60vh] px-4 text-center">
                <div className="w-20 h-20 rounded-full bg-gradient-to-br from-neon-pink to-neon-red flex items-center justify-center mb-6 shadow-lg shadow-neon-pink/50">
                  <span className="text-4xl font-bold text-white">M</span>
                </div>
                <h2
                  className="text-3xl font-bold mb-3 text-white"
                  style={{ fontFamily: 'Space Grotesk, system-ui, sans-serif' }}
                >
                  Welcome to Maya
                </h2>
                <p className="text-white/60 max-w-md mb-8">
                  Your local AI assistant. Type your message or use voice input to
                  start a conversation.
                </p>
                <div className="flex flex-wrap gap-2 justify-center">
                  <div className="px-3 py-1 rounded-full bg-neon-pink/10 text-neon-pink text-sm font-medium border border-neon-pink/20">
                    Voice & Text
                  </div>
                  <div className="px-3 py-1 rounded-full bg-neon-green/10 text-neon-green text-sm font-medium border border-neon-green/20">
                    Real-time responses
                  </div>
                  <div className="px-3 py-1 rounded-full bg-neon-red/10 text-neon-red text-sm font-medium border border-neon-red/20">
                    100% Local
                  </div>
                </div>
              </div>
            ) : (
              <div className="py-4">
                {messages.map((message) => (
                  <ChatMessage key={message.id} message={message} />
                ))}
                <div ref={messagesEndRef} />
              </div>
            )}
          </div>
        </main>

        {/* Error Display */}
        {error && (
          <div className="max-w-4xl mx-auto w-full px-4 py-3">
            <div className="bg-red-900/20 border border-red-800 rounded-lg p-3 text-sm text-red-200 flex items-center justify-between">
              <div>
                <strong>Error:</strong> {error}
              </div>
              <button
                onClick={() => setError(null)}
                className="ml-4 text-red-400 hover:text-red-200 font-medium"
                aria-label="Dismiss error"
              >
                ✕
              </button>
            </div>
          </div>
        )}

        {/* Input Area */}
        <InputArea
          recordingState={recorder.state}
          onStartRecording={handleStartRecording}
          onStopRecording={handleStopRecording}
          onSendText={handleTextInput}
          onStopStream={handleStopStream}
          disabled={isInputDisabled}
          isStreaming={isStreaming}
          thinkEnabled={thinkEnabled}
          onThinkToggle={setThinkEnabled}
        />

        {/* Audio Player Status */}
        {player.state === 'playing' && (
          <div className="bg-background py-3 border-t border-white/10">
            <div className="max-w-4xl mx-auto px-4 flex items-center justify-center gap-3 text-sm text-white/60">
              <div className="flex gap-1">
                <div className="w-1 h-4 bg-neon-pink rounded-full animate-pulse" />
                <div
                  className="w-1 h-4 bg-neon-green rounded-full animate-pulse"
                  style={{ animationDelay: '0.15s' }}
                />
                <div
                  className="w-1 h-4 bg-neon-red rounded-full animate-pulse"
                  style={{ animationDelay: '0.3s' }}
                />
              </div>
              <span>Playing response...</span>
              <button
                onClick={player.stop}
                className="ml-2 text-xs underline hover:no-underline text-white"
              >
                Stop
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;
