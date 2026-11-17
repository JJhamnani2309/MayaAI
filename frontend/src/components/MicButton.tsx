import { Microphone, Stop } from '@phosphor-icons/react';
import type { RecordingState } from '../hooks/useAudioRecorder';

interface MicButtonProps {
  state: RecordingState;
  onStart: () => void;
  onStop: () => void;
  disabled?: boolean;
}

export function MicButton({ state, onStart, onStop, disabled }: MicButtonProps) {
  const isRecording = state === 'recording';
  const isProcessing = state === 'processing';

  const handleClick = () => {
    if (isRecording) {
      onStop();
    } else if (!isProcessing) {
      onStart();
    }
  };

  return (
    <div className="relative flex items-center justify-center">
      {/* Pulse ring animation when recording */}
      {isRecording && (
        <>
          <div className="absolute inset-0 rounded-full bg-destructive opacity-75 pulse-ring" />
          <div
            className="absolute inset-0 rounded-full bg-destructive opacity-75 pulse-ring"
            style={{ animationDelay: '0.5s' }}
          />
        </>
      )}

      <button
        onClick={handleClick}
        disabled={disabled || isProcessing}
        className={`
          relative w-16 h-16 rounded-full
          flex items-center justify-center
          transition-all duration-200
          focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2
          disabled:opacity-50 disabled:cursor-not-allowed
          ${
            isRecording
              ? 'bg-destructive text-white shadow-lg shadow-destructive/50 scale-110'
              : 'bg-gradient-to-r from-neon-pink to-neon-orange text-white hover:scale-105 shadow-md shadow-neon-pink/50'
          }
          ${isProcessing ? 'cursor-wait' : 'cursor-pointer'}
        `}
        style={{
          outline: isRecording ? '2px solid #FF4500' : '2px solid #FF1493',
        } as React.CSSProperties}
        aria-label={
          isRecording
            ? 'Stop recording'
            : isProcessing
            ? 'Processing...'
            : 'Start recording'
        }
        aria-pressed={isRecording}
      >
        {isProcessing ? (
          <div className="flex gap-1">
            <div className="w-2 h-2 bg-current rounded-full loading-dot" />
            <div className="w-2 h-2 bg-current rounded-full loading-dot" />
            <div className="w-2 h-2 bg-current rounded-full loading-dot" />
          </div>
        ) : isRecording ? (
          <Stop size={32} weight="fill" />
        ) : (
          <Microphone size={32} weight="fill" />
        )}
      </button>

      {/* Label */}
      <div className="absolute -bottom-8 left-1/2 -translate-x-1/2 whitespace-nowrap text-sm text-muted-foreground">
        {isRecording
          ? 'Recording...'
          : isProcessing
          ? 'Processing...'
          : 'Click to speak'}
      </div>
    </div>
  );
}
