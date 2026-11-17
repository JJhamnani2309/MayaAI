import { User, Robot } from '@phosphor-icons/react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import remarkGfm from 'remark-gfm';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import type { Message } from '../types';

interface ChatMessageProps {
  message: Message;
}

export function ChatMessage({ message }: ChatMessageProps) {
  const isUser = message.role === 'user';

  return (
    <div
      className="flex gap-3 p-4 bg-transparent"
    >
      <div
        className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
          isUser
            ? 'bg-neon-green text-black shadow-lg shadow-neon-green/40'
            : 'bg-secondary text-white shadow-lg shadow-secondary/40'
        }`}
        aria-hidden="true"
      >
        {isUser ? <User size={20} weight="bold" /> : <Robot size={20} weight="bold" />}
      </div>

      <div className="flex-1 min-w-0">
        <div className="text-sm font-medium mb-1 text-muted-foreground">
          {isUser ? 'You' : 'Maya'}
        </div>
        <div
          className={`text-base leading-relaxed prose prose-invert max-w-none
            prose-p:my-2 prose-p:leading-relaxed
            prose-headings:text-white prose-headings:font-semibold
            prose-h1:text-2xl prose-h2:text-xl prose-h3:text-lg
            prose-strong:text-white prose-strong:font-semibold
            prose-code:text-neon-pink prose-code:bg-white/5 prose-code:px-1 prose-code:py-0.5 prose-code:rounded
            prose-pre:bg-[#1a1a1a] prose-pre:border prose-pre:border-white/10
            prose-a:text-neon-green prose-a:no-underline hover:prose-a:underline
            prose-ul:my-2 prose-ol:my-2
            prose-li:my-1
            ${message.isStreaming ? 'typing-cursor' : ''}`}
        >
          {message.content ? (
            <ReactMarkdown
              remarkPlugins={[remarkMath, remarkGfm]}
              rehypePlugins={[rehypeKatex]}
            >
              {message.content}
            </ReactMarkdown>
          ) : (
            <span className="text-muted-foreground">
              Thinking...
            </span>
          )}
        </div>
        {!message.isStreaming && (
          <div className="text-xs text-muted-foreground mt-2">
            {message.timestamp.toLocaleTimeString()}
          </div>
        )}
      </div>
    </div>
  );
}
