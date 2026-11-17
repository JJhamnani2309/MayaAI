import { useState } from 'react';
import { PaperPlaneRight, Microphone, Stop, Brain } from '@phosphor-icons/react';
import type { RecordingState } from '../hooks/useAudioRecorder';

interface InputAreaProps {
  recordingState: RecordingState;
  onStartRecording: () => void;
  onStopRecording: () => void;
  onSendText: (text: string) => void;
  onStopStream?: () => void;
  disabled?: boolean;
  isStreaming?: boolean;
  thinkEnabled?: boolean;
  onThinkToggle?: (enabled: boolean) => void;
}

export function InputArea({
  recordingState,
  onStartRecording,
  onStopRecording,
  onSendText,
  onStopStream,
  disabled,
  isStreaming,
  thinkEnabled = false,
  onThinkToggle,
}: InputAreaProps) {
  const [textInput, setTextInput] = useState('');

  const isRecording = recordingState === 'recording';
  const isProcessing = recordingState === 'processing';

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (textInput.trim() && !isStreaming) {
      onSendText(textInput.trim());
      setTextInput('');
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const handleMicClick = () => {
    if (isRecording) {
      onStopRecording();
    } else if (!isProcessing) {
      onStartRecording();
    }
  };

  return (
    <div className="bg-background">
      <div className="max-w-4xl mx-auto px-4 py-6">
        {/* Think toggle */}
        {onThinkToggle && (
          <div className="flex items-center justify-center mb-3">
            <button
              onClick={() => onThinkToggle(!thinkEnabled)}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                thinkEnabled
                  ? 'bg-neon-pink/20 text-neon-pink border border-neon-pink/30'
                  : 'bg-white/5 text-white/60 border border-white/10 hover:bg-white/10'
              }`}
              aria-label="Toggle think mode"
            >
              <Brain size={18} weight={thinkEnabled ? 'fill' : 'regular'} />
              <span>{thinkEnabled ? 'Think Mode On' : 'Think Mode Off'}</span>
            </button>
          </div>
        )}

        {/* Combined input box with mic and send buttons */}
        <form onSubmit={handleSubmit}>
          <div className="relative flex items-center gap-2 bg-muted rounded-2xl p-2 border border-border focus-within:border-secondary transition-colors">
            <input
              type="text"
              value={textInput}
              onChange={(e) => setTextInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Type your message or use voice..."
              disabled={disabled || isStreaming || isRecording || isProcessing}
              className="flex-1 bg-transparent px-4 py-3 text-foreground placeholder:text-muted-foreground focus:outline-none disabled:opacity-50"
            />

            {/* Mic button */}
            <button
              type="button"
              onClick={handleMicClick}
              disabled={disabled || isProcessing}
              className={`relative w-11 h-11 rounded-xl flex items-center justify-center transition-all duration-200 disabled:opacity-40 disabled:cursor-not-allowed ${
                isRecording
                  ? 'bg-destructive text-white shadow-lg shadow-destructive/50 scale-105'
                  : 'bg-secondary text-white hover:scale-105 shadow-md shadow-secondary/30'
              } ${isProcessing ? 'cursor-wait' : ''}`}
              aria-label={isRecording ? 'Stop recording' : isProcessing ? 'Processing...' : 'Start recording'}
            >
              {/* Pulse ring animation when recording */}
              {isRecording && (
                <>
                  <div className="absolute inset-0 rounded-xl bg-destructive opacity-75 pulse-ring" />
                  <div
                    className="absolute inset-0 rounded-xl bg-destructive opacity-75 pulse-ring"
                    style={{ animationDelay: '0.5s' }}
                  />
                </>
              )}

              {isProcessing ? (
                <div className="flex gap-0.5">
                  <div className="w-1.5 h-1.5 bg-current rounded-full loading-dot" />
                  <div className="w-1.5 h-1.5 bg-current rounded-full loading-dot" />
                  <div className="w-1.5 h-1.5 bg-current rounded-full loading-dot" />
                </div>
              ) : isRecording ? (
                <Stop size={22} weight="fill" />
              ) : (
                <Microphone size={22} weight="fill" />
              )}
            </button>

            {/* Send/Stop button */}
            <button
              type={isStreaming ? 'button' : 'submit'}
              onClick={isStreaming ? onStopStream : undefined}
              disabled={isStreaming ? false : (!textInput.trim() || disabled || isRecording || isProcessing)}
              className={`w-11 h-11 rounded-xl flex items-center justify-center transition-all duration-200 hover:scale-105 shadow-md disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:scale-100 ${
                isStreaming
                  ? 'bg-red-600 hover:bg-red-700 text-white shadow-red-600/30'
                  : 'bg-secondary text-white shadow-secondary/30'
              }`}
              aria-label={isStreaming ? 'Stop generating' : 'Send message'}
            >
              {isStreaming ? (
                <Stop size={22} weight="fill" />
              ) : (
                <PaperPlaneRight size={22} weight="fill" />
              )}
            </button>
          </div>
        </form>

        {/* Status text */}
        {isRecording && (
          <div className="text-center mt-3 text-sm text-secondary font-medium animate-pulse">
            🎤 Recording...
          </div>
        )}
        {isProcessing && (
          <div className="text-center mt-3 text-sm text-muted-foreground">
            Processing audio...
          </div>
        )}
      </div>
    </div>
  );
}
