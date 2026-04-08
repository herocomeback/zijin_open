/**
 * Playground 页面
 * 在线测试 Chat/Embeddings/Images，支持 inspect 查看路由决策
 * Chat 支持流式 SSE 响应，包含 Sentry 监控埋点
 */
'use client';

import React, { useState, useRef, useEffect } from 'react';
import { playgroundChat, playgroundEmbeddings, playgroundImages, getPlaygroundChatStreamUrl, getModels } from '@/lib/api/gateway-admin/endpoints';
import type {
  PlaygroundChatRequest,
  PlaygroundChatResponse,
  PlaygroundEmbeddingsRequest,
  PlaygroundEmbeddingsResponse,
  PlaygroundImagesRequest,
  PlaygroundImagesResponse,
  ChatMessage,
  ModelRoute,
} from '@/lib/api/gateway-admin/types';
import { GatewayAdminError } from '@/lib/api/gateway-admin/client';
import { showErrorToast, showWarningToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Switch } from '@/components/ui/switch';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';
import { fetchSSE } from '@/lib/sse/fetchSSE';

type TabType = 'chat' | 'embeddings' | 'images';

function PlaygroundContent() {
  const [activeTab, setActiveTab] = useState<TabType>('chat');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // 模型列表
  const [availableModels, setAvailableModels] = useState<ModelRoute[]>([]);
  const [isLoadingModels, setIsLoadingModels] = useState(true);

  // Chat 状态
  const [chatModel, setChatModel] = useState('');
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([
    { role: 'system', content: 'You are a helpful assistant.' },
  ]);
  const [chatResponse, setChatResponse] = useState<PlaygroundChatResponse | null>(null);
  const [streamingContent, setStreamingContent] = useState('');
  const [displayedContent, setDisplayedContent] = useState(''); // 打字机显示的内容
  const [useStream, setUseStream] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);
  const messagesContainerRef = useRef<HTMLDivElement | null>(null);
  const typewriterRef = useRef<NodeJS.Timeout | null>(null);

  // 自动滚动到底部
  const scrollToBottom = () => {
    if (messagesContainerRef.current) {
      messagesContainerRef.current.scrollTop = messagesContainerRef.current.scrollHeight;
    }
  };

  // 打字机效果：逐字显示 streamingContent
  useEffect(() => {
    // 如果不是流式模式或没有新内容，直接显示
    if (!useStream || !isLoading) {
      setDisplayedContent(streamingContent);
      return;
    }

    // 如果 streamingContent 比 displayedContent 长，启动打字机效果
    if (streamingContent.length > displayedContent.length) {
      // 清除之前的定时器
      if (typewriterRef.current) {
        clearInterval(typewriterRef.current);
      }

      let currentIndex = displayedContent.length;

      typewriterRef.current = setInterval(() => {
        if (currentIndex < streamingContent.length) {
          // 每次显示 1-3 个字符，模拟更自然的打字效果
          const charsToAdd = Math.min(2, streamingContent.length - currentIndex);
          currentIndex += charsToAdd;
          setDisplayedContent(streamingContent.slice(0, currentIndex));
        } else {
          // 已经显示完毕
          if (typewriterRef.current) {
            clearInterval(typewriterRef.current);
            typewriterRef.current = null;
          }
        }
      }, 20); // 20ms 间隔，每秒约 50 次更新
    }

    return () => {
      if (typewriterRef.current) {
        clearInterval(typewriterRef.current);
        typewriterRef.current = null;
      }
    };
  }, [streamingContent, useStream, isLoading]);

  // 当消息或显示内容变化时滚动到底部
  useEffect(() => {
    scrollToBottom();
  }, [chatMessages, displayedContent]);

  // 流式结束时清理打字机状态
  useEffect(() => {
    if (!isLoading) {
      // 确保显示完整内容
      setDisplayedContent(streamingContent);
      if (typewriterRef.current) {
        clearInterval(typewriterRef.current);
        typewriterRef.current = null;
      }
    }
  }, [isLoading, streamingContent]);

  // Embeddings 状态
  const [embeddingsModel, setEmbeddingsModel] = useState('');
  const [embeddingsInput, setEmbeddingsInput] = useState('');
  const [embeddingsResponse, setEmbeddingsResponse] = useState<PlaygroundEmbeddingsResponse | null>(null);

  // Images 状态
  const [imagesModel, setImagesModel] = useState('');
  const [imagesPrompt, setImagesPrompt] = useState('');
  const [imagesResponse, setImagesResponse] = useState<PlaygroundImagesResponse | null>(null);

  // 通用设置
  const [inspect, setInspect] = useState(true);

  // 加载模型列表
  useEffect(() => {
    async function loadModels() {
      setIsLoadingModels(true);
      try {
        const response = await getModels({ enabled: true, limit: 200 });
        const models = response.items || [];
        setAvailableModels(models);
        // 设置默认模型（如果有且当前未设置）
        if (models.length > 0) {
          const firstModel = models[0];
          setChatModel((prev) => prev || firstModel.alias);
          setEmbeddingsModel((prev) => prev || firstModel.alias);
          setImagesModel((prev) => prev || firstModel.alias);
        }
      } catch (err) {
        showErrorToast(err, '加载模型列表失败');
      } finally {
        setIsLoadingModels(false);
      }
    }
    loadModels();
  }, []);

  // ============ Chat ============
  function addChatMessage(role: 'user' | 'assistant', content: string) {
    setChatMessages((prev) => [...prev, { role, content }]);
  }

  /**
   * 处理流式 Chat 响应
   */
  async function handleChatSubmitStream(finalMessages: ChatMessage[] = chatMessages) {
    // 检查模型是否已选择
    if (!chatModel || chatModel.trim() === '') {
      showWarningToast('请选择模型', '请先选择一个模型');
      return;
    }

    setIsLoading(true);
    setError(null);
    setChatResponse(null);
    setStreamingContent('');

    const abortController = new AbortController();
    abortControllerRef.current = abortController;

    try {
      const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;

      const request: PlaygroundChatRequest = {
        model: chatModel,
        messages: finalMessages,
        temperature: 0.7,
        max_tokens: 500,
        stream: true,
      };

      const url = getPlaygroundChatStreamUrl(inspect);
      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
      };

      if (token) {
        headers['Authorization'] = `Bearer ${token}`;
      }

      let accumulatedContent = '';

      await fetchSSE(url, {
        method: 'POST',
        headers,
        body: request,
        signal: abortController.signal,
        onOpen: () => {
          console.log('[SSE] Connection opened');
        },
        onMessage: (frame) => {
          const { data } = frame;
          
          // 调试日志
          console.log('[SSE] Received frame:', data);

          // 检查是否是结束标记
          if (data === '[DONE]') {
            // 流结束，将累积的内容添加到消息列表
            if (accumulatedContent) {
              addChatMessage('assistant', accumulatedContent);
              setStreamingContent(''); // 清空流式内容
            }
            return;
          }

          // 尝试解析 JSON chunk
          try {
            const parsed = JSON.parse(data);
            
            // 调试日志
            if (typeof window !== 'undefined' && (window as any).DEBUG_SSE) {
              console.log('[SSE] Parsed JSON:', parsed);
            }

            // 处理路由信息（inspect 模式下的第一个事件）
            if (parsed.route) {
              setChatResponse({
                route: parsed.route,
                response: {
                  id: 'stream-session',
                  model: chatModel,
                  choices: [],
                  usage: {
                    prompt_tokens: 0,
                    completion_tokens: 0,
                    total_tokens: 0,
                  },
                },
              });
              return;
            }

            // 处理流式响应块（包含 delta 字段）
            if (parsed.choices && parsed.choices.length > 0) {
              const choice = parsed.choices[0];
              const delta = choice.delta || {};
              
              // 支持 content 和 reasoning 字段（Ollama 可能使用 reasoning）
              const content = delta.content || delta.reasoning || '';
              if (content) {
                accumulatedContent += content;
                setStreamingContent(accumulatedContent);
              }

              // 如果流结束（finish_reason 不为 null）
              if (choice.finish_reason) {
                if (accumulatedContent) {
                  addChatMessage('assistant', accumulatedContent);
                  setStreamingContent(''); // 清空流式内容
                }
              }
            }

            // 如果是最后一块并包含元数据
            if (parsed.usage) {
              setChatResponse((prev) => ({
                route: prev?.route || { provider: 'stream', model: chatModel },
                response: {
                  id: parsed.id || 'stream-session',
                  model: parsed.model || chatModel,
                  choices: [{ message: { role: 'assistant', content: accumulatedContent } }],
                  usage: {
                    prompt_tokens: parsed.usage?.prompt_tokens ?? 0,
                    completion_tokens: parsed.usage?.completion_tokens ?? 0,
                    total_tokens: parsed.usage?.total_tokens ?? 0,
                  },
                },
              }));
            } else if (parsed.choices?.[0]?.finish_reason) {
              // 流结束时，即使没有 usage 也要更新 response（确保有基本结构）
              setChatResponse((prev) => ({
                route: prev?.route || { provider: 'stream', model: chatModel },
                response: {
                  id: parsed.id || prev?.response?.id || 'stream-session',
                  model: parsed.model || prev?.response?.model || chatModel,
                  choices: [{ message: { role: 'assistant', content: accumulatedContent } }],
                  usage: prev?.response?.usage || {
                    prompt_tokens: 0,
                    completion_tokens: 0,
                    total_tokens: 0,
                  },
                },
              }));
            }
          } catch (e) {
            // 如果不是 JSON，当作纯文本内容附加
            if (data && data.trim() && !data.startsWith('data:')) {
              accumulatedContent += data;
              setStreamingContent(accumulatedContent);
            }
          }
        },
        onError: (err) => {
          // 404 或 501 → 回退到同步模式
          if (err.message.includes('404') || err.message.includes('501')) {
            showWarningToast('流式未启用', '已回退到同步模式');
            setUseStream(false);
            // 自动重试一次（同步模式）
            handleChatSubmitSync();
            return;
          }
          showErrorToast(err, 'Chat 流式请求失败');
        },
      });
    } catch (err) {
      if (err instanceof Error && err.name !== 'AbortError') {
        showErrorToast(err, 'Chat 流式请求失败');
      }
    } finally {
      setIsLoading(false);
      abortControllerRef.current = null;
    }
  }

  /**
   * 处理同步 Chat 响应
   */
  async function handleChatSubmitSync(finalMessages: ChatMessage[] = chatMessages) {
    // 检查模型是否已选择
    if (!chatModel || chatModel.trim() === '') {
      showWarningToast('请选择模型', '请先选择一个模型');
      return;
    }

    setIsLoading(true);
    setError(null);
    setChatResponse(null);
    setStreamingContent('');

    try {
      const request: PlaygroundChatRequest = {
        model: chatModel,
        messages: finalMessages,
        temperature: 0.7,
        max_tokens: 500,
        stream: false,
      };

      const response = await playgroundChat(request, inspect);
      setChatResponse(response);

      // 将 assistant 响应添加到消息列表
      if (response.response.choices.length > 0) {
        const assistantMessage = response.response.choices[0].message;
        addChatMessage('assistant', assistantMessage.content);
      }
    } catch (err) {
      showErrorToast(err, 'Chat 请求失败');
    } finally {
      setIsLoading(false);
    }
  }

  async function handleChatSubmit() {
    // 检查模型是否已选择
    if (!chatModel || chatModel.trim() === '') {
      showWarningToast('请选择模型', '请先选择一个模型');
      return;
    }

    // 检查输入框中是否有未添加的消息，如果有则自动添加
    const input = document.getElementById('chat-user-input') as HTMLTextAreaElement;
    let newMessages = [...chatMessages];
    if (input && input.value.trim()) {
      const userMessage = { role: 'user' as const, content: input.value.trim() };
      newMessages.push(userMessage);
      addChatMessage('user', input.value.trim());
      input.value = '';
    }
    
    // 检查是否有用户消息（包括刚添加的）
    if (newMessages.filter((m) => m.role === 'user').length === 0) {
      showWarningToast('请至少添加一条用户消息', 'Chat 需要至少一条 user 角色的消息');
      return;
    }
    
    // 传递最新的消息列表给子函数
    if (useStream) {
      await handleChatSubmitStream(newMessages);
    } else {
      await handleChatSubmitSync(newMessages);
    }
  }

  function handleStopStream() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
      setIsLoading(false);
    }
  }

  // ============ Embeddings ============
  async function handleEmbeddingsSubmit() {
    if (!embeddingsInput.trim()) {
      showWarningToast('请输入文本', '请输入需要生成 Embeddings 的文本内容');
      return;
    }

    setIsLoading(true);
    setError(null);
    setEmbeddingsResponse(null);

    try {
      const request: PlaygroundEmbeddingsRequest = {
        model: embeddingsModel,
        input: embeddingsInput.split('\n').filter((line) => line.trim()),
      };

      const response = await playgroundEmbeddings(request, inspect);
      setEmbeddingsResponse(response);
    } catch (err) {
      showErrorToast(err, 'Embeddings 请求失败');
    } finally {
      setIsLoading(false);
    }
  }

  // ============ Images ============
  async function handleImagesSubmit() {
    if (!imagesPrompt.trim()) {
      showWarningToast('请输入 Prompt', '请输入图像生成的提示词');
      return;
    }

    setIsLoading(true);
    setError(null);
    setImagesResponse(null);

    try {
      const request: PlaygroundImagesRequest = {
        model: imagesModel,
        prompt: imagesPrompt,
        n: 1,
        size: '1024x1024',
      };

      const response = await playgroundImages(request, inspect);
      setImagesResponse(response);
    } catch (err) {
      showErrorToast(err, 'Images 请求失败');
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="p-8">
      <h1 className="text-3xl font-bold mb-6 text-foreground">Playground</h1>

      {/* Inspect 开关 */}
      <div className="mb-4 flex items-center space-x-2">
        <Switch checked={inspect} onCheckedChange={setInspect} />
        <span className="text-sm text-foreground">启用 Inspect（显示路由决策）</span>
      </div>

      {/* 错误提示 */}
      {error && (
        <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-4 rounded text-red-800 dark:text-red-200 mb-4">
          {error}
        </div>
      )}

      <Tabs value={activeTab} onValueChange={(value) => setActiveTab(value as TabType)}>
        <TabsList className="grid w-full grid-cols-3">
          <TabsTrigger value="chat">Chat</TabsTrigger>
          <TabsTrigger value="embeddings">Embeddings</TabsTrigger>
          <TabsTrigger value="images">Images</TabsTrigger>
        </TabsList>

        <TabsContent value="chat">
          <div className="mt-6 flex gap-4">
            {/* 左侧：设置面板（收窄） */}
            <div className="w-64 flex-shrink-0">
              <div className="bg-card border border-border rounded-lg shadow p-4 sticky top-4">
                <h2 className="text-sm font-semibold mb-3 text-foreground">设置</h2>

                {/* 模型选择 */}
                <div className="mb-3">
                  <label className="block text-xs font-medium mb-1 text-muted-foreground">模型</label>
                  <Select value={chatModel || undefined} onValueChange={setChatModel} disabled={isLoadingModels || isLoading || availableModels.length === 0}>
                    <SelectTrigger className="h-8 text-sm">
                      <SelectValue placeholder={isLoadingModels ? '加载中...' : availableModels.length === 0 ? '暂无模型' : '选择模型'} />
                    </SelectTrigger>
                    {availableModels.length > 0 && (
                      <SelectContent>
                        {availableModels.map((model) => (
                          <SelectItem key={model.alias} value={model.alias}>
                            {model.display_name || model.alias}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    )}
                  </Select>
                </div>

                {/* 流式开关 */}
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-xs text-muted-foreground">流式响应</span>
                  <Switch checked={useStream} onCheckedChange={setUseStream} disabled={isLoading} />
                </div>

                {/* System Prompt */}
                <div className="mb-3">
                  <label className="block text-xs font-medium mb-1 text-muted-foreground">System Prompt</label>
                  <Textarea
                    value={chatMessages.find(m => m.role === 'system')?.content || ''}
                    onChange={(e) => {
                      setChatMessages(prev => {
                        const systemIdx = prev.findIndex(m => m.role === 'system');
                        if (systemIdx >= 0) {
                          const newMessages = [...prev];
                          newMessages[systemIdx] = { role: 'system', content: e.target.value };
                          return newMessages;
                        }
                        return [{ role: 'system', content: e.target.value }, ...prev];
                      });
                    }}
                    placeholder="You are a helpful assistant."
                    rows={3}
                    className="text-xs"
                  />
                </div>

                {/* 清空对话 */}
                <Button
                  variant="outline"
                  size="sm"
                  className="w-full text-xs"
                  onClick={() => {
                    const systemPrompt = chatMessages.find(m => m.role === 'system');
                    setChatMessages(systemPrompt ? [systemPrompt] : [{ role: 'system', content: 'You are a helpful assistant.' }]);
                    setChatResponse(null);
                    setStreamingContent('');
                    setDisplayedContent('');
                  }}
                >
                  清空对话
                </Button>

                {/* 路由信息（如果有） */}
                {inspect && chatResponse?.route && (
                  <div className="mt-4 pt-3 border-t border-border">
                    <h3 className="text-xs font-medium mb-2 text-muted-foreground">路由信息</h3>
                    <div className="text-xs space-y-1 text-foreground">
                      <p>Provider: {chatResponse.route.provider}</p>
                      <p>Model: {chatResponse.route.model}</p>
                    </div>
                  </div>
                )}

                {/* Token 用量（如果有） */}
                {chatResponse?.response?.usage && (
                  <div className="mt-3 pt-3 border-t border-border">
                    <h3 className="text-xs font-medium mb-2 text-muted-foreground">用量统计</h3>
                    <div className="text-xs space-y-1 text-foreground">
                      <p>Prompt: {chatResponse.response.usage.prompt_tokens}</p>
                      <p>Completion: {chatResponse.response.usage.completion_tokens}</p>
                      <p>Total: {chatResponse.response.usage.total_tokens}</p>
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* 右侧：聊天主区域 */}
            <div className="flex-1 flex flex-col bg-card border border-border rounded-lg shadow overflow-hidden" style={{ height: 'calc(100vh - 220px)', minHeight: '500px' }}>
              {/* 消息列表区域 */}
              <div ref={messagesContainerRef} className="flex-1 overflow-y-auto p-4 space-y-4">
                {chatMessages.filter(m => m.role !== 'system').length === 0 && !displayedContent ? (
                  <div className="h-full flex items-center justify-center text-muted-foreground text-sm">
                    开始对话吧...
                  </div>
                ) : (
                  <>
                    {chatMessages.filter(m => m.role !== 'system').map((msg, idx) => (
                      <div
                        key={idx}
                        className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                      >
                        <div
                          className={`max-w-[80%] rounded-lg px-4 py-2 ${
                            msg.role === 'user'
                              ? 'bg-primary text-primary-foreground'
                              : 'bg-muted text-foreground'
                          }`}
                        >
                          <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                        </div>
                      </div>
                    ))}
                    {/* 流式响应中的内容（打字机效果） */}
                    {displayedContent && useStream && isLoading && (
                      <div className="flex justify-start">
                        <div className="max-w-[80%] rounded-lg px-4 py-2 bg-muted text-foreground">
                          <p className="text-sm whitespace-pre-wrap">{displayedContent}<span className="inline-block w-2 h-4 bg-foreground/50 animate-pulse ml-0.5 align-middle" /></p>
                        </div>
                      </div>
                    )}
                  </>
                )}
              </div>

              {/* 输入区域 */}
              <div className="border-t border-border p-4 bg-background">
                <div className="flex gap-2">
                  <Textarea
                    id="chat-user-input"
                    placeholder="输入消息... (Ctrl+Enter 发送)"
                    rows={2}
                    className="flex-1 resize-none"
                    onKeyDown={(e) => {
                      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                        e.preventDefault();
                        handleChatSubmit();
                      }
                    }}
                    disabled={isLoading}
                  />
                  <div className="flex flex-col gap-2">
                    {isLoading && useStream ? (
                      <Button
                        onClick={handleStopStream}
                        variant="destructive"
                        className="h-full"
                      >
                        停止
                      </Button>
                    ) : (
                      <Button
                        onClick={handleChatSubmit}
                        disabled={isLoading}
                        className="h-full"
                      >
                        {isLoading ? '发送中...' : '发送'}
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="embeddings">
          <div className="mt-6 flex gap-4">
            {/* 左侧：设置面板（收窄） */}
            <div className="w-72 flex-shrink-0">
              <div className="bg-card border border-border rounded-lg shadow p-4 sticky top-4">
                <h2 className="text-sm font-semibold mb-3 text-foreground">设置</h2>

                {/* 模型选择 */}
                <div className="mb-3">
                  <label className="block text-xs font-medium mb-1 text-muted-foreground">模型</label>
                  <Select value={embeddingsModel || undefined} onValueChange={setEmbeddingsModel} disabled={isLoadingModels || isLoading || availableModels.length === 0}>
                    <SelectTrigger className="h-8 text-sm">
                      <SelectValue placeholder={isLoadingModels ? '加载中...' : availableModels.length === 0 ? '暂无模型' : '选择模型'} />
                    </SelectTrigger>
                    {availableModels.length > 0 && (
                      <SelectContent>
                        {availableModels.map((model) => (
                          <SelectItem key={model.alias} value={model.alias}>
                            {model.display_name || model.alias}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    )}
                  </Select>
                </div>

                {/* 输入文本 */}
                <div className="mb-3">
                  <label className="block text-xs font-medium mb-1 text-muted-foreground">输入文本（每行一条）</label>
                  <Textarea
                    value={embeddingsInput}
                    onChange={(e) => setEmbeddingsInput(e.target.value)}
                    placeholder="输入文本内容..."
                    rows={6}
                    className="text-xs"
                  />
                </div>

                {/* 提交按钮 */}
                <Button
                  onClick={handleEmbeddingsSubmit}
                  disabled={isLoading}
                  size="sm"
                  className="w-full"
                >
                  {isLoading ? '请求中...' : '生成 Embeddings'}
                </Button>

                {/* 路由信息（如果有） */}
                {inspect && embeddingsResponse?.route && (
                  <div className="mt-4 pt-3 border-t border-border">
                    <h3 className="text-xs font-medium mb-2 text-muted-foreground">路由信息</h3>
                    <div className="text-xs space-y-1 text-foreground">
                      <p>Provider: {embeddingsResponse.route.provider}</p>
                      <p>Model: {embeddingsResponse.route.model}</p>
                    </div>
                  </div>
                )}

                {/* 成本信息（如果有） */}
                {embeddingsResponse?.response?.usage && (
                  <div className="mt-3 pt-3 border-t border-border">
                    <h3 className="text-xs font-medium mb-2 text-muted-foreground">费用</h3>
                    <div className="text-xs text-foreground">
                      <p>Cost: ${embeddingsResponse.response.usage.cost_usd.toFixed(4)}</p>
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* 右侧：结果展示区域 */}
            <div className="flex-1 bg-card border border-border rounded-lg shadow overflow-hidden" style={{ height: 'calc(100vh - 220px)', minHeight: '400px' }}>
              <div className="p-4 border-b border-border bg-muted/30">
                <h2 className="text-sm font-semibold text-foreground">Embeddings 向量结果</h2>
              </div>
              <div className="p-4 overflow-y-auto" style={{ height: 'calc(100% - 48px)' }}>
                {embeddingsResponse ? (
                  <div className="space-y-3">
                    {embeddingsResponse.response.data.map((item, idx) => (
                      <div key={idx} className="bg-muted/50 rounded-lg p-3">
                        <div className="flex items-center justify-between mb-2">
                          <span className="text-sm font-medium text-foreground">向量 {idx + 1}</span>
                          <span className="text-xs text-muted-foreground">维度: {item.embedding.length}</span>
                        </div>
                        <div className="bg-background rounded p-2 font-mono text-xs text-muted-foreground overflow-x-auto">
                          [{item.embedding.slice(0, 8).map(v => v.toFixed(6)).join(', ')}...]
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="h-full flex items-center justify-center text-muted-foreground text-sm">
                    输入文本并点击"生成 Embeddings"查看结果
                  </div>
                )}
              </div>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="images">
          <div className="mt-6 flex gap-4">
            {/* 左侧：设置面板（收窄） */}
            <div className="w-72 flex-shrink-0">
              <div className="bg-card border border-border rounded-lg shadow p-4 sticky top-4">
                <h2 className="text-sm font-semibold mb-3 text-foreground">设置</h2>

                {/* 模型选择 */}
                <div className="mb-3">
                  <label className="block text-xs font-medium mb-1 text-muted-foreground">模型</label>
                  <Select value={imagesModel || undefined} onValueChange={setImagesModel} disabled={isLoadingModels || isLoading || availableModels.length === 0}>
                    <SelectTrigger className="h-8 text-sm">
                      <SelectValue placeholder={isLoadingModels ? '加载中...' : availableModels.length === 0 ? '暂无模型' : '选择模型'} />
                    </SelectTrigger>
                    {availableModels.length > 0 && (
                      <SelectContent>
                        {availableModels.map((model) => (
                          <SelectItem key={model.alias} value={model.alias}>
                            {model.display_name || model.alias}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    )}
                  </Select>
                </div>

                {/* Prompt 输入 */}
                <div className="mb-3">
                  <label className="block text-xs font-medium mb-1 text-muted-foreground">Prompt</label>
                  <Textarea
                    value={imagesPrompt}
                    onChange={(e) => setImagesPrompt(e.target.value)}
                    placeholder="a friendly robot reading a medical journal, flat style"
                    rows={5}
                    className="text-xs"
                  />
                </div>

                {/* 提交按钮 */}
                <Button
                  onClick={handleImagesSubmit}
                  disabled={isLoading}
                  size="sm"
                  className="w-full"
                >
                  {isLoading ? '生成中...' : '生成图像'}
                </Button>

                {/* 路由信息（如果有） */}
                {inspect && imagesResponse?.route && (
                  <div className="mt-4 pt-3 border-t border-border">
                    <h3 className="text-xs font-medium mb-2 text-muted-foreground">路由信息</h3>
                    <div className="text-xs space-y-1 text-foreground">
                      <p>Provider: {imagesResponse.route.provider}</p>
                      <p>Model: {imagesResponse.route.model}</p>
                    </div>
                  </div>
                )}

                {/* 成本信息（如果有） */}
                {imagesResponse?.response?.usage && (
                  <div className="mt-3 pt-3 border-t border-border">
                    <h3 className="text-xs font-medium mb-2 text-muted-foreground">费用</h3>
                    <div className="text-xs text-foreground">
                      <p>Cost: ${imagesResponse.response.usage.cost_usd.toFixed(4)}</p>
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* 右侧：图像展示区域 */}
            <div className="flex-1 bg-card border border-border rounded-lg shadow overflow-hidden" style={{ height: 'calc(100vh - 220px)', minHeight: '400px' }}>
              <div className="p-4 border-b border-border bg-muted/30">
                <h2 className="text-sm font-semibold text-foreground">生成结果</h2>
              </div>
              <div className="p-4 overflow-y-auto" style={{ height: 'calc(100% - 48px)' }}>
                {imagesResponse ? (
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    {imagesResponse.response.data.map((item, idx) => (
                      <div key={idx} className="bg-muted/50 rounded-lg p-3">
                        <img
                          src={item.url}
                          alt={`Generated ${idx + 1}`}
                          className="w-full rounded border border-border mb-2"
                        />
                        <div className="flex items-center justify-between">
                          <span className="text-xs text-muted-foreground">图像 {idx + 1}</span>
                          <a
                            href={item.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-primary hover:underline text-xs"
                          >
                            查看原图 →
                          </a>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="h-full flex items-center justify-center text-muted-foreground text-sm">
                    输入 Prompt 并点击"生成图像"查看结果
                  </div>
                )}
              </div>
            </div>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}

import { RequireAdmin } from '@/components/access/RequireAdmin';

export default function Page() {
  return <RequireAdmin><PlaygroundContent /></RequireAdmin>;
}
