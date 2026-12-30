import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Button, Input } from 'antd';
import { RobotOutlined, SendOutlined, UserOutlined } from '@ant-design/icons';

import { MODULE_MOCK, mockReply } from '../mock/replies';
import type { ChatMessage, ModuleKey } from '../types/chat';

interface Props {
  module: ModuleKey;
  title: string;
  subtitle: string;
  icon: ReactNode;
}

function currentTime(): string {
  return new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
}

function nextId(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

/** 模拟的对话面板：输入问题后本地生成回复，不发送任何网络请求 */
export default function ChatPanel({ module, title, subtitle, icon }: Props) {
  const mock = MODULE_MOCK[module];
  const [messages, setMessages] = useState<ChatMessage[]>(() => [
    {
      id: 'greeting',
      role: 'assistant',
      content: mock.greeting,
      time: currentTime(),
    },
  ]);
  const [input, setInput] = useState('');
  const [typing, setTyping] = useState(false);

  const bodyRef = useRef<HTMLDivElement>(null);
  const timerRef = useRef<number | null>(null);

  // 切换模块时重置会话
  useEffect(() => {
    setMessages([
      {
        id: 'greeting',
        role: 'assistant',
        content: MODULE_MOCK[module].greeting,
        time: currentTime(),
      },
    ]);
    setInput('');
    setTyping(false);
    if (timerRef.current) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, [module]);

  useEffect(() => {
    bodyRef.current?.scrollTo({
      top: bodyRef.current.scrollHeight,
      behavior: 'smooth',
    });
  }, [messages, typing]);

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearTimeout(timerRef.current);
    };
  }, []);

  const onSend = (preset?: string) => {
    const text = (preset ?? input).trim();
    if (!text || typing) return;

    if (!preset) setInput('');

    setMessages((prev) => [
      ...prev,
      { id: nextId(), role: 'user', content: text, time: currentTime() },
    ]);
    setTyping(true);

    timerRef.current = window.setTimeout(() => {
      setMessages((prev) => [
        ...prev,
        {
          id: nextId(),
          role: 'assistant',
          content: mockReply(module, text),
          time: currentTime(),
        },
      ]);
      setTyping(false);
      timerRef.current = null;
    }, 650);
  };

  return (
    <div className="chat-page">
      <header className="chat-header">
        <div className="chat-header-icon">{icon}</div>
        <div>
          <div className="chat-title">{title}</div>
          <div className="chat-subtitle">{subtitle}</div>
        </div>
      </header>

      <div className="chat-body" ref={bodyRef}>
        {messages.map((m) => (
          <div key={m.id} className={`msg-row ${m.role}`}>
            <div className={`avatar ${m.role}`}>
              {m.role === 'assistant' ? <RobotOutlined /> : <UserOutlined />}
            </div>
            <div className="msg-content">
              <div className="bubble">{m.content}</div>
              <span className="msg-time">{m.time}</span>
            </div>
          </div>
        ))}

        {typing && (
          <div className="msg-row assistant">
            <div className="avatar assistant">
              <RobotOutlined />
            </div>
            <div className="msg-content">
              <div className="bubble">
                <span className="typing">
                  <span />
                  <span />
                  <span />
                </span>
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="suggestions">
        {mock.suggestions.map((s) => (
          <span key={s} className="suggestion-chip" onClick={() => onSend(s)}>
            {s}
          </span>
        ))}
      </div>

      <div className="composer">
        <Input.TextArea
          value={input}
          variant="borderless"
          autoSize={{ minRows: 1, maxRows: 4 }}
          placeholder="输入你的问题，Enter 发送，Shift + Enter 换行"
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              onSend();
            }
          }}
        />
        <Button
          type="primary"
          className="composer-send"
          icon={<SendOutlined />}
          loading={typing}
          onClick={() => onSend()}
        >
          发送
        </Button>
      </div>

      <div className="chat-tip">当前为前端本地模拟回复，仅用于界面展示与联调占位</div>
    </div>
  );
}
