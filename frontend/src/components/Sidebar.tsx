import { useState, useEffect } from 'react';
import {
  PencilSimpleLine,
  ChatCircle,
  Trash,
  Cpu,
  Cloud,
  Brain,
  CaretDown,
  X,
} from '@phosphor-icons/react';
import type { Conversation, MemoryItem } from '../types';
import { api } from '../services/api';

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
  onNewConversation: () => void;
  currentConversationId: string | null;
  onSelectConversation: (conversationId: string) => void;
  selectedModel: string;
  onModelChange: (model: string) => void;
  apiConfig: ApiConfig;
  onApiConfigChange: (config: ApiConfig) => void;
  refreshToken: number;
}

export interface CloudApiKey {
  id: string;
  name: string;
  apiKey: string;
  provider: 'openai' | 'anthropic' | 'google' | 'groq' | 'other';
  models: string[];
}

export interface ApiConfig {
  useCloudApi: boolean;
  apiKeys: CloudApiKey[];
  selectedApiKeyId?: string;
  selectedModel?: string;
}

export function Sidebar({
  isOpen,
  onClose,
  onNewConversation,
  currentConversationId,
  onSelectConversation,
  selectedModel,
  onModelChange,
  apiConfig,
  onApiConfigChange,
  refreshToken,
}: SidebarProps) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [showModelSettings, setShowModelSettings] = useState(false);
  const [showApiSettings, setShowApiSettings] = useState(false);
  const [showMemory, setShowMemory] = useState(false);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [isLoadingMemories, setIsLoadingMemories] = useState(false);
  const [localModels] = useState(['qwen3:4b', 'qwen3.5:4b']);
  const [newApiKeyName, setNewApiKeyName] = useState('');
  const [newApiKey, setNewApiKey] = useState('');
  const [newApiProvider, setNewApiProvider] = useState<'openai' | 'anthropic' | 'google' | 'groq' | 'other'>('openai');
  const [customProviderName, setCustomProviderName] = useState('');
  const [newApiModels, setNewApiModels] = useState('');
  const [isAddingApiKey, setIsAddingApiKey] = useState(false);

  // Reload after a completed response so resumed sessions move to the top.
  useEffect(() => {
    void loadConversations();
  }, [refreshToken]);

  // Reload conversations when sidebar opens (mobile)
  useEffect(() => {
    if (isOpen) {
      void loadConversations();
    }
  }, [isOpen]);

  const loadConversations = async () => {
    try {
      const convs = await api.getConversations();
      setConversations(convs);
    } catch (err) {
      console.error('Failed to load conversations:', err);
    }
  };

  const loadMemories = async () => {
    setIsLoadingMemories(true);
    try {
      setMemories(await api.getMemories());
    } catch (err) {
      console.error('Failed to load memories:', err);
    } finally {
      setIsLoadingMemories(false);
    }
  };

  const handleToggleMemory = () => {
    const opening = !showMemory;
    setShowMemory(opening);
    if (opening) {
      void loadMemories();
    }
  };

  const handleDeleteMemory = async (id: string) => {
    try {
      await api.deleteMemory(id);
      setMemories((current) => current.filter((memory) => memory.id !== id));
    } catch (err) {
      console.error('Failed to delete memory:', err);
    }
  };

  const handleClearMemories = async () => {
    if (!confirm('Clear Maya’s saved memory index? Your conversations will remain.')) return;
    try {
      await api.clearMemories();
      setMemories([]);
    } catch (err) {
      console.error('Failed to clear memories:', err);
    }
  };

  const handleDeleteConversation = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (confirm('Delete this conversation?')) {
      try {
        await api.deleteConversation(id);
        await loadConversations();
        if (currentConversationId === id) {
          onNewConversation();
        }
      } catch (err) {
        console.error('Failed to delete conversation:', err);
      }
    }
  };

  const handleAddApiKey = () => {
    if (!newApiKeyName.trim() || !newApiKey.trim() || !newApiModels.trim()) {
      alert('Please fill in all fields');
      return;
    }

    // If "other" is selected, require custom provider name
    if (newApiProvider === 'other' && !customProviderName.trim()) {
      alert('Please specify the provider name (e.g., groq, mistral, cohere)');
      return;
    }

    const modelsArray = newApiModels.split(',').map(m => m.trim()).filter(m => m);

    // Use custom provider name if "other" is selected
    const providerToUse = newApiProvider === 'other' ? customProviderName : newApiProvider;

    console.log('[Sidebar] Adding API key:', {
      name: newApiKeyName,
      provider: providerToUse,
      modelsInput: newApiModels,
      modelsArray: modelsArray,
      modelsCount: modelsArray.length,
    });

    const newKey: CloudApiKey = {
      id: Date.now().toString(),
      name: newApiKeyName,
      apiKey: newApiKey,
      provider: providerToUse as any,
      models: modelsArray,
    };

    console.log('[Sidebar] Created API key object:', newKey);

    onApiConfigChange({
      ...apiConfig,
      apiKeys: [...apiConfig.apiKeys, newKey],
    });

    // Reset form
    setNewApiKeyName('');
    setNewApiKey('');
    setNewApiModels('');
    setCustomProviderName('');
    setIsAddingApiKey(false);
  };

  const handleDeleteApiKey = (id: string) => {
    onApiConfigChange({
      ...apiConfig,
      apiKeys: apiConfig.apiKeys.filter(k => k.id !== id),
      selectedApiKeyId: apiConfig.selectedApiKeyId === id ? undefined : apiConfig.selectedApiKeyId,
    });
  };

  const handleSelectCloudModel = (apiKeyId: string, model: string) => {
    console.log('[Sidebar] Cloud model selected:', { apiKeyId, model });
    onApiConfigChange({
      ...apiConfig,
      useCloudApi: true,
      selectedApiKeyId: apiKeyId,
      selectedModel: model,
    });
  };

  return (
    <>
      {/* Backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={onClose}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed top-0 left-0 h-full w-[260px] bg-[#171717] border-r border-white/10 z-50 flex flex-col transition-transform duration-300 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        } lg:translate-x-0`}
      >
        {/* Header */}
        <div className="border-b border-white/10">
          <div className="flex items-center justify-between p-3">
            <h2 className="text-lg font-bold text-white" style={{ fontFamily: 'Space Grotesk, system-ui, sans-serif' }}>
              Maya
            </h2>
            <button
              onClick={onClose}
              className="lg:hidden p-1 hover:bg-white/10 rounded transition-colors"
              aria-label="Close sidebar"
            >
              <X size={20} weight="bold" className="text-white/70" />
            </button>
          </div>

          {/* Active Model Indicator */}
          <div className="px-3 pb-3">
            <div className="text-xs text-white/50 mb-1">Active Model:</div>
            <div className="text-sm font-medium text-white flex items-center gap-2">
              {apiConfig.useCloudApi && apiConfig.selectedModel ? (
                <>
                  <Cloud size={14} weight="fill" className="text-neon-green" />
                  <span className="text-neon-green">{apiConfig.selectedModel}</span>
                </>
              ) : (
                <>
                  <Cpu size={14} weight="fill" className="text-neon-pink" />
                  <span className="text-neon-pink">{selectedModel}</span>
                </>
              )}
            </div>
          </div>
        </div>

        {/* New Chat Button */}
        <div className="p-3">
          <button
            onClick={onNewConversation}
            className="w-full flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-white/5 transition-colors text-white/90"
          >
            <PencilSimpleLine size={18} weight="regular" />
            <span className="text-sm font-medium">New chat</span>
          </button>
        </div>

        {/* Model Settings */}
        <div className="px-3 pb-2">
          <button
            onClick={() => setShowModelSettings(!showModelSettings)}
            className="w-full flex items-center justify-between px-3 py-2 rounded-lg hover:bg-white/5 transition-colors text-white/90"
          >
            <div className="flex items-center gap-2">
              <Cpu size={18} weight="regular" />
              <span className="text-sm">Local Model</span>
            </div>
            <CaretDown
              size={16}
              weight="bold"
              className={`transition-transform ${showModelSettings ? 'rotate-180' : ''}`}
            />
          </button>
          {showModelSettings && (
            <div className="mt-1 ml-3 space-y-1">
              {localModels.map((model) => (
                <button
                  key={model}
                  onClick={() => {
                    onModelChange(model);
                    onApiConfigChange({ ...apiConfig, useCloudApi: false });
                  }}
                  className={`w-full text-left px-3 py-1.5 rounded text-sm transition-colors ${
                    selectedModel === model && !apiConfig.useCloudApi
                      ? 'bg-neon-pink/20 text-neon-pink'
                      : 'text-white/70 hover:bg-white/5 hover:text-white'
                  }`}
                >
                  {model}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Cloud API Settings */}
        <div className="px-3 pb-2">
          <button
            onClick={() => setShowApiSettings(!showApiSettings)}
            className="w-full flex items-center justify-between px-3 py-2 rounded-lg hover:bg-white/5 transition-colors text-white/90"
          >
            <div className="flex items-center gap-2">
              <Cloud size={18} weight="regular" />
              <span className="text-sm">Cloud API</span>
            </div>
            <CaretDown
              size={16}
              weight="bold"
              className={`transition-transform ${showApiSettings ? 'rotate-180' : ''}`}
            />
          </button>
          {showApiSettings && (
            <div className="mt-2 ml-3 space-y-2 max-h-[300px] overflow-y-auto">
              {/* List existing API keys */}
              {apiConfig.apiKeys.map((apiKey) => {
                console.log('[Sidebar] Rendering API key:', {
                  id: apiKey.id,
                  name: apiKey.name,
                  provider: apiKey.provider,
                  models: apiKey.models,
                  modelsCount: apiKey.models?.length || 0,
                });
                return (
                <div key={apiKey.id} className="border border-white/10 rounded-lg p-2 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-white">{apiKey.name}</span>
                    <button
                      onClick={() => handleDeleteApiKey(apiKey.id)}
                      className="text-red-400 hover:text-red-300 text-xs"
                    >
                      <Trash size={14} weight="regular" />
                    </button>
                  </div>
                  <div className="text-xs text-white/50">{apiKey.provider}</div>
                  {apiKey.models && apiKey.models.length > 0 ? (
                    <select
                      value={
                        apiConfig.selectedApiKeyId === apiKey.id && apiConfig.useCloudApi
                          ? apiConfig.selectedModel
                          : ''
                      }
                      onChange={(e) => handleSelectCloudModel(apiKey.id, e.target.value)}
                      className="w-full px-2 py-1 bg-[#1a1a1a] border border-white/10 rounded text-xs text-white
                                 hover:bg-[#222222] focus:outline-none focus:ring-2 focus:ring-neon-pink/50
                                 [&>option]:bg-[#1a1a1a] [&>option]:text-white"
                    >
                      <option value="" className="bg-[#1a1a1a] text-white">Select model...</option>
                      {apiKey.models.map((model) => (
                        <option key={model} value={model} className="bg-[#1a1a1a] text-white">
                          {model}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <div className="text-xs text-yellow-400">⚠️ No models configured</div>
                  )}
                </div>
              )})}


              {/* Warning about cloud API */}
              <div className="text-xs text-yellow-400/80 bg-yellow-400/10 border border-yellow-400/20 rounded p-2">
                ⚠️ Cloud API calls currently route through local backend. Ensure your backend can access cloud APIs.
              </div>

              {/* Add new API key form */}
              {isAddingApiKey ? (
                <div className="border border-neon-pink/30 rounded-lg p-2 space-y-2">
                  <input
                    type="text"
                    placeholder="Name (e.g., OpenAI Key 1)"
                    value={newApiKeyName}
                    onChange={(e) => setNewApiKeyName(e.target.value)}
                    className="w-full px-2 py-1.5 bg-[#1a1a1a] border border-white/10 rounded text-sm text-white placeholder:text-white/30
                               hover:bg-[#222222] focus:outline-none focus:ring-2 focus:ring-neon-pink/50"
                  />
                  <select
                    value={newApiProvider}
                    onChange={(e) => setNewApiProvider(e.target.value as any)}
                    className="w-full px-2 py-1.5 bg-[#1a1a1a] border border-white/10 rounded text-sm text-white
                               hover:bg-[#222222] focus:outline-none focus:ring-2 focus:ring-neon-pink/50
                               [&>option]:bg-[#1a1a1a] [&>option]:text-white"
                  >
                    <option value="openai" className="bg-[#1a1a1a] text-white">OpenAI</option>
                    <option value="anthropic" className="bg-[#1a1a1a] text-white">Anthropic</option>
                    <option value="google" className="bg-[#1a1a1a] text-white">Google Gemini</option>
                    <option value="groq" className="bg-[#1a1a1a] text-white">Groq</option>
                    <option value="other" className="bg-[#1a1a1a] text-white">Other</option>
                  </select>
                  {newApiProvider === 'other' && (
                    <input
                      type="text"
                      placeholder="Provider name (e.g., groq, mistral, cohere)"
                      value={customProviderName}
                      onChange={(e) => setCustomProviderName(e.target.value)}
                      className="w-full px-2 py-1.5 bg-[#1a1a1a] border border-white/10 rounded text-sm text-white placeholder:text-white/30
                                 hover:bg-[#222222] focus:outline-none focus:ring-2 focus:ring-neon-pink/50"
                    />
                  )}
                  <input
                    type="password"
                    placeholder="API Key"
                    value={newApiKey}
                    onChange={(e) => setNewApiKey(e.target.value)}
                    className="w-full px-2 py-1.5 bg-[#1a1a1a] border border-white/10 rounded text-sm text-white placeholder:text-white/30
                               hover:bg-[#222222] focus:outline-none focus:ring-2 focus:ring-neon-pink/50"
                  />
                  <input
                    type="text"
                    placeholder="Models (comma-separated, e.g., qwen/qwen3.8-27b)"
                    value={newApiModels}
                    onChange={(e) => setNewApiModels(e.target.value)}
                    className="w-full px-2 py-1.5 bg-[#1a1a1a] border border-white/10 rounded text-sm text-white placeholder:text-white/30
                               hover:bg-[#222222] focus:outline-none focus:ring-2 focus:ring-neon-pink/50"
                  />
                  <div className="flex gap-2">
                    <button
                      onClick={handleAddApiKey}
                      className="flex-1 px-3 py-1.5 bg-neon-pink text-white rounded text-sm font-medium hover:bg-neon-pink/80 transition-colors"
                    >
                      Add
                    </button>
                    <button
                      onClick={() => setIsAddingApiKey(false)}
                      className="flex-1 px-3 py-1.5 bg-white/5 text-white rounded text-sm hover:bg-white/10 transition-colors"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <button
                  onClick={() => setIsAddingApiKey(true)}
                  className="w-full px-3 py-2 bg-white/5 hover:bg-white/10 text-white/70 rounded-lg text-sm transition-colors"
                >
                  + Add API Key
                </button>
              )}
            </div>
          )}
        </div>

        {/* Separator Line */}
        <div className="mx-3 my-3 border-t border-white/10"></div>

        {/* Persistent memory */}
        <div className="px-3 pb-3">
          <button
            onClick={handleToggleMemory}
            className="w-full flex items-center justify-between px-3 py-2 rounded-lg hover:bg-white/5 transition-colors text-white/90"
          >
            <span className="flex items-center gap-2 text-sm">
              <Brain size={18} weight="regular" />
              Memory
            </span>
            <CaretDown size={16} weight="bold" className={`transition-transform ${showMemory ? 'rotate-180' : ''}`} />
          </button>
          {showMemory && (
            <div className="mt-2 space-y-2">
              <p className="px-2 text-xs leading-relaxed text-white/45">
                Maya uses saved facts and past exchanges when they are relevant.
              </p>
              <button
                onClick={handleClearMemories}
                disabled={!memories.length}
                className="w-full px-3 py-1.5 rounded text-xs text-red-300 border border-red-400/20 hover:bg-red-500/10 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Clear saved memory
              </button>
              <div className="max-h-56 overflow-y-auto space-y-1.5">
                {isLoadingMemories ? (
                  <p className="px-2 py-2 text-xs text-white/40">Loading memories…</p>
                ) : memories.length === 0 ? (
                  <p className="px-2 py-2 text-xs text-white/40">No memories saved yet.</p>
                ) : memories.map((memory) => (
                  <div key={memory.id} className="rounded-lg border border-white/10 bg-white/[0.03] p-2">
                    <div className="flex items-start gap-2">
                      <div className="min-w-0 flex-1">
                        <p className="text-xs font-medium capitalize text-neon-green">{memory.kind}</p>
                        <p className="mt-0.5 text-xs leading-relaxed text-white/75 line-clamp-3">{memory.content}</p>
                        <p className="mt-1 text-[10px] text-white/35 truncate">{memory.conversation_title}</p>
                      </div>
                      <button
                        onClick={() => void handleDeleteMemory(memory.id)}
                        className="p-1 text-red-400/80 hover:text-red-300"
                        aria-label="Delete memory"
                      >
                        <Trash size={14} weight="regular" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Conversations List */}
        <div className="flex-1 overflow-y-auto px-3">
          <div className="mb-2 text-xs font-semibold text-white/50 uppercase tracking-wide">
            Recent Conversations
          </div>
          <div className="space-y-1">
            {conversations.length === 0 ? (
              <p className="text-sm text-white/30 px-3 py-2">No conversations yet</p>
            ) : (
              conversations.map((conv) => (
                <button
                  key={conv.id}
                  onClick={() => onSelectConversation(conv.id)}
                  className={`w-full group flex items-center gap-2 px-3 py-2 rounded-lg transition-colors ${
                    currentConversationId === conv.id
                      ? 'bg-white/10 text-white'
                      : 'text-white/70 hover:bg-white/5 hover:text-white'
                  }`}
                >
                  <ChatCircle size={16} weight="regular" className="flex-shrink-0" />
                  <span className="flex-1 text-left text-sm truncate">
                    {conv.title || 'Untitled'}
                  </span>
                  <button
                    onClick={(e) => handleDeleteConversation(conv.id, e)}
                    className="opacity-0 group-hover:opacity-100 p-1 hover:bg-red-500/20 rounded transition-all"
                    aria-label="Delete conversation"
                  >
                    <Trash size={14} weight="regular" className="text-red-400" />
                  </button>
                </button>
              ))
            )}
          </div>
        </div>
      </aside>
    </>
  );
}
