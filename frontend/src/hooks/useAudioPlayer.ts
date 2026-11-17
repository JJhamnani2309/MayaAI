import { useState, useRef, useCallback, useEffect } from 'react';

export type PlaybackState = 'idle' | 'playing' | 'paused';

export function useAudioPlayer() {
  const [state, setState] = useState<PlaybackState>('idle');
  const [error, setError] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const play = useCallback(async (audioBlob: Blob) => {
    try {
      setError(null);

      // Stop any currently playing audio
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }

      const audio = new Audio(URL.createObjectURL(audioBlob));

      audio.onplay = () => setState('playing');
      audio.onpause = () => setState('paused');
      audio.onended = () => {
        setState('idle');
        URL.revokeObjectURL(audio.src);
        audioRef.current = null;
      };
      audio.onerror = () => {
        setError('Failed to play audio');
        setState('idle');
        URL.revokeObjectURL(audio.src);
        audioRef.current = null;
      };

      audioRef.current = audio;
      await audio.play();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to play audio';
      setError(message);
      setState('idle');
      console.error('Playback error:', err);
    }
  }, []);

  const pause = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause();
    }
  }, []);

  const resume = useCallback(async () => {
    if (audioRef.current && state === 'paused') {
      try {
        await audioRef.current.play();
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to resume audio';
        setError(message);
        console.error('Resume error:', err);
      }
    }
  }, [state]);

  const stop = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      URL.revokeObjectURL(audioRef.current.src);
      audioRef.current = null;
      setState('idle');
    }
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (audioRef.current) {
        audioRef.current.pause();
        URL.revokeObjectURL(audioRef.current.src);
      }
    };
  }, []);

  return {
    state,
    error,
    play,
    pause,
    resume,
    stop,
  };
}
