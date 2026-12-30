import { useEffect, useRef, useState } from 'react';
import { Button, Input, Tag } from 'antd';
import { PlusOutlined, RobotOutlined, SendOutlined, UserOutlined } from '@ant-design/icons';

import { sendChat } from './api';
import type { ChatMessage, Recommendation } from './types';

const SUGGESTIONS = [
  '预算 3000 元，55 寸，主要看电影',
  '客厅 3 米距离，想上 Mini LED，预算 6000',
  '小米电视 S Mini LED 2026 65 寸和 75 寸怎么选？',
  '接 PS5 打游戏，有什么高刷机型推荐？',
];

const GREETING =
  '你好，我是小米电视售前智能导购。告诉我你的预算、观看距离/尺寸和主要用途，我来帮你从在售机型里挑合适的电视。';

function nextId(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

function RecCard({ rec }: { rec: Recommendation }) {
  return (
    <div className="rec-card">
      <div className="rec-head">
        <div className="rec-name">{rec.series}</div>
        <span className="rec-size">{rec.size} 英寸</span>
      </div>
      <div className="rec-model">型号 {rec.model}</div>
      <div className="rec-price">
        <span className="rec-price-main">
          ¥{rec.price.toLocaleString()}
          <small> 参考价</small>
        </span>
        {rec.price_low ? (
          <span className="rec-price-low">近期补贴参考价约 ¥{rec.price_low.toLocaleString()}</span>
        ) : null}
      </div>
      {rec.tags.length > 0 && (
        <div className="rec-tags">
          {rec.tags.map((t) => (
            <span key={t} className="rec-tag">
              {t}
            </span>
          ))}
        </div>
      )}
      {rec.reason && <div className="rec-reason">{rec.reason}</div>}
    </div>
  );
}

export default function App() {
  const [sessionId, setSessionId] = useState(() => `zfy-${Date.now()}`);
  const [messages, setMessages] = useState<ChatMessage[]>([
    { id: 'greeting', role: 'assistant', content: GREETING },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const bodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bodyRef.current?.scrollTo({ top: bodyRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages, loading]);

  const onReset = () => {
    if (loading) return;
    setSessionId(`zfy-${Date.now()}`);
    setMessages([{ id: 'greeting', role: 'assistant', content: GREETING }]);
    setInput('');
  };

  const onSend = async (preset?: string) => {
    const text = (preset ?? input).trim();
    if (!text || loading) return;
    if (!preset) setInput('');
    setMessages((prev) => [...prev, { id: nextId(), role: 'user', content: text }]);
    setLoading(true);
    try {
      const resp = await sendChat(sessionId, text);
      setMessages((prev) => [
        ...prev,
        {
          id: nextId(),
          role: 'assistant',
          content: resp.answer,
          recommendations: resp.recommendations,
          sources: resp.sources,
        },
      ]);
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        {
          id: nextId(),
          role: 'assistant',
          content: `请求失败：${(e as Error).message}。请确认售前后端已启动（http://127.0.0.1:8001）。`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page">
      <header className="header">
        <div className="header-left">
          <div className="logo">
            <RobotOutlined />
          </div>
          <div>
            <div className="title">售前智能导购</div>
            <div className="subtitle">小米电视 · 需求分析 / 机型推荐 / 参数对比</div>
          </div>
        </div>
        <div className="header-actions">
          <Tag color="orange">zfy · /api/presale · :8001</Tag>
          <Button size="small" icon={<PlusOutlined />} onClick={onReset} disabled={loading}>
            新对话
          </Button>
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
              {m.recommendations && m.recommendations.length > 0 && (
                <div className="rec-grid">
                  {m.recommendations.map((rec) => (
                    <RecCard key={rec.id} rec={rec} />
                  ))}
                </div>
              )}
              {m.sources && m.sources.length > 0 && (
                <div className="sources">数据来源：{m.sources.join('；')}</div>
              )}
            </div>
          </div>
        ))}

        {loading && (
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
        {SUGGESTIONS.map((s) => (
          <span key={s} className="chip" onClick={() => onSend(s)}>
            {s}
          </span>
        ))}
      </div>

      <div className="composer">
        <Input.TextArea
          value={input}
          variant="borderless"
          autoSize={{ minRows: 1, maxRows: 4 }}
          placeholder="描述你的需求，例如：预算 4000，客厅 3 米，主要看电影和接 PS5"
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
          loading={loading}
          onClick={() => onSend()}
        >
          发送
        </Button>
      </div>

      <div className="tip">售前独立调试页 · 正在对接 zfy 售前 Agent（DeepSeek + 小米电视真实商品库）</div>
    </div>
  );
}
