import React, { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { Bot, Send, User as UserIcon } from 'lucide-react';
import { assistantApi } from '../services/api';

interface Message {
  role: 'user' | 'assistant';
  text: string;
  meta?: string;
}

const SUGGESTIONS = [
  'Summarize the flagged anomalies and their severity.',
  'Explain the largest unmatched reconciliation discrepancies.',
  'Give me a concise financial summary of total volume and net cash flow.',
];

export const AssistantPage: React.FC = () => {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      text: 'Hello! I am the FinRecon AI Finance Assistant. Ask me about reconciliation discrepancies, flagged anomalies, or overall financial performance. Every answer is grounded strictly in your live database records.',
      meta: 'Ready · Ollama + Analytical Fallback',
    },
  ]);
  const [input, setInput] = useState('');
  const [useOllama, setUseOllama] = useState(true);
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const sendQuestion = async (question: string) => {
    if (!question.trim() || loading) return;
    setMessages((prev) => [...prev, { role: 'user', text: question }]);
    setInput('');
    setLoading(true);
    try {
      const res = await assistantApi.query(question, useOllama);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          meta: `${res.used_ollama ? 'Ollama' : 'DB Fallback'} · ${res.model_used}`,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: err?.response?.data?.detail ?? 'Unable to query assistant right now.',
          meta: 'Error',
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900 tracking-tight">AI Finance Assistant</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Database-grounded natural-language analysis powered by local Ollama (llama3.2:3b).
          </p>
        </div>
        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 bg-white border border-slate-200 px-3 py-2 rounded-lg">
          <input
            type="checkbox"
            checked={useOllama}
            onChange={(e) => setUseOllama(e.target.checked)}
            className="accent-brand-teal"
          />
          Use Local Ollama LLM
        </label>
      </div>

      <div className="flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            onClick={() => sendQuestion(s)}
            className="text-xs rounded-full border border-slate-200 bg-white hover:border-brand-teal hover:text-brand-teal px-3.5 py-1.5 text-slate-600 transition-colors"
          >
            {s}
          </button>
        ))}
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm flex flex-col h-[520px]">
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              {m.role === 'assistant' && (
                <div className="h-8 w-8 rounded-lg bg-brand-teal/10 text-brand-teal flex items-center justify-center shrink-0">
                  <Bot className="h-4 w-4" />
                </div>
              )}
              <div
                className={`max-w-2xl rounded-xl px-4 py-3 text-sm whitespace-pre-wrap leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-navy-900 text-white'
                    : 'bg-slate-50 text-slate-800 border border-slate-200'
                }`}
              >
                {m.text}
                {m.meta && <p className="mt-2 text-[11px] text-slate-400">{m.meta}</p>}
              </div>
              {m.role === 'user' && (
                <div className="h-8 w-8 rounded-lg bg-slate-200 text-slate-700 flex items-center justify-center shrink-0">
                  <UserIcon className="h-4 w-4" />
                </div>
              )}
            </div>
          ))}
          {loading && (
            <div className="flex gap-3">
              <div className="h-8 w-8 rounded-lg bg-brand-teal/10 text-brand-teal flex items-center justify-center">
                <Bot className="h-4 w-4 animate-pulse" />
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 px-4 py-3 text-sm text-slate-500">
                Analyzing live database metrics...
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuestion(input);
          }}
          className="p-4 border-t border-slate-200 flex gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about unmatched transactions, anomalies, or net cash flow..."
            className="flex-1 rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-teal"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-teal hover:bg-teal-800 text-white px-4 py-2.5 text-sm font-medium disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            Send
          </button>
        </form>
      </div>
    </motion.div>
  );
};
