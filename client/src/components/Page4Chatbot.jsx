import React, { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Bot,
  ChevronDown,
  ChevronUp,
  Database,
  FileSearch,
  Loader2,
  Send,
  Sparkles,
  User,
} from "lucide-react";
import { DOMAIN_MAP } from "../constants/domains.js";

export default function Page4Chatbot({
  domain,
  staticSummary,
  chunksIndexed,
  starterQuestions,
  messages,
  isSending,
  onSendMessage,
}) {
  const [input, setInput] = useState("");
  const [expandedChunks, setExpandedChunks] = useState({});
  const bottomRef = useRef(null);
  const domainInfo = DOMAIN_MAP[domain] || null;

  useEffect(() => {
    setExpandedChunks({});
  }, [domain, starterQuestions]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || isSending) return;
    onSendMessage(input.trim());
    setInput("");
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const toggleChunks = (idx) => {
    setExpandedChunks((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <span className="inline-flex items-center gap-1.5 text-[11px] font-mono font-semibold uppercase tracking-wider text-[#00684A] bg-[#E3FCF7] border-[1.5px] border-[#00684A] px-2.5 py-1 rounded-md mb-2">
            Page 04 · Grounded RAG Q&amp;A
          </span>
          <h1 className="font-display text-2xl font-bold tracking-tight text-slate-900">
            Grounded Vector RAG Chatbot
          </h1>
          <p className="text-sm text-slate-700 mt-1">
            Answers strictly from ChromaDB cosine similarity retrieval &amp; pre-computed collection summaries—zero live MongoDB queries during chat.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {domainInfo && (
            <span className="text-xs font-semibold bg-[#E3FCF7] border-[1.5px] border-[#00684A] text-[#00684A] px-3 py-1.5 rounded-lg">
              {domainInfo.label}
            </span>
          )}
          <span className="text-xs font-mono font-medium bg-white border-[1.5px] border-[#64748B] text-slate-800 px-3 py-1.5 rounded-lg">
            {chunksIndexed.toLocaleString()} chunks
          </span>
          <span className="text-xs font-mono font-semibold bg-[#E3FCF7] border-[1.5px] border-[#00684A] text-[#00684A] px-3 py-1.5 rounded-lg">
            gemini-3.5-flash-lite
          </span>
        </div>
      </header>

      <section className="bg-white border-[1.5px] border-[#64748B] rounded-2xl flex flex-col h-[calc(100vh-12.5rem)] min-h-[520px] overflow-hidden shadow-xs">
        {/* Top Context Strip */}
        <div className="px-5 py-3 border-b-[1.5px] border-slate-300 bg-[#F6F8F7] flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs text-slate-700">
            <Database className="w-3.5 h-3.5 text-[#00684A]" />
            <span className="font-mono font-medium">
              {staticSummary?.databaseCount || 0} DB(s) · {staticSummary?.totalCollections || 0} collection(s) ·{" "}
              {(staticSummary?.totalDocuments || 0).toLocaleString()} exact rows
            </span>
          </div>
          <span className="text-[11px] font-mono font-semibold text-[#00684A] bg-[#E3FCF7] border border-[#00684A] px-2 py-0.5 rounded">
            HNSW Cosine · TOP_K=8
          </span>
        </div>

        {/* Messages Area */}
        <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-5 space-y-5 bg-[#F6F8F7]/70">
          {messages.length === 0 && (
            <div className="max-w-2xl mx-auto py-8 text-center space-y-5">
              <div className="inline-flex items-center gap-2 text-xs font-semibold text-[#00684A] bg-[#E3FCF7] border-[1.5px] border-[#00684A] px-3.5 py-1.5 rounded-full">
                <Sparkles className="w-3.5 h-3.5" />
                <span>
                  {domainInfo
                    ? `${domainInfo.label} · ChromaDB Vector Index Ready`
                    : "ChromaDB Vector Index Ready"}
                </span>
              </div>
              <p className="text-sm text-slate-700">
                Ask natural-language questions about record counts, top-10 rankings, anomalies, or specific documents. Every answer cites retrieved <code className="font-mono text-xs bg-[#E3FCF7] text-[#00684A] border border-[#00684A]/40 px-1.5 py-0.5 rounded">[collection:_id]</code> sources.
              </p>

              {starterQuestions?.length > 0 && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-left">
                  {starterQuestions.map((q, idx) => (
                    <button
                      key={idx}
                      type="button"
                      disabled={isSending}
                      onClick={() => onSendMessage(q)}
                      className="p-3.5 rounded-xl bg-white hover:bg-[#E3FCF7] border-[1.5px] border-[#64748B] hover:border-[#00684A] text-xs sm:text-sm text-slate-900 font-medium transition text-left shadow-xs"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {messages.map((msg, idx) => {
            const isUser = msg.role === "user";
            const hasChunks = !isUser && msg.retrievedChunks && msg.retrievedChunks.length > 0;
            const isChunksOpen = Boolean(expandedChunks[idx]);

            return (
              <div
                key={idx}
                className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
              >
                {!isUser && (
                  <div className="w-8 h-8 rounded-xl bg-[#E3FCF7] border-[1.5px] border-[#00684A] flex items-center justify-center text-[#00684A] shrink-0 mt-0.5">
                    <Bot className="w-4 h-4" />
                  </div>
                )}

                <div
                  className={`max-w-[88%] sm:max-w-[80%] rounded-2xl px-4 py-3 ${
                    isUser
                      ? "bg-[#00684A] text-white border-[1.5px] border-[#00523A] shadow-xs"
                      : msg.isError
                      ? "bg-rose-50 border-[1.5px] border-rose-600 text-rose-900"
                      : "bg-white border-[1.5px] border-[#64748B] text-slate-900 shadow-xs"
                  }`}
                >
                  {isUser ? (
                    <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                  ) : (
                    <>
                      <div className="atlas-markdown text-sm">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                      </div>

                      {/* Citations */}
                      {msg.sources && msg.sources.length > 0 && (
                        <div className="mt-3 pt-2.5 border-t border-slate-200 flex flex-wrap items-center gap-1.5">
                          <span className="text-[11px] font-semibold text-slate-600 mr-1">Sources:</span>
                          {msg.sources.map((src, sIdx) => (
                            <span
                              key={sIdx}
                              className="text-[11px] font-mono bg-[#E3FCF7] border border-[#00684A] text-[#00684A] px-2 py-0.5 rounded-md"
                            >
                              {src}
                            </span>
                          ))}
                        </div>
                      )}

                      {/* Expandable View Retrieved Context Drawer */}
                      {hasChunks && (
                        <div className="mt-2.5">
                          <button
                            type="button"
                            onClick={() => toggleChunks(idx)}
                            className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700 hover:text-[#00684A] transition"
                          >
                            <FileSearch className="w-3.5 h-3.5" />
                            <span>
                              {isChunksOpen
                                ? "Hide Retrieved Context"
                                : `View Retrieved Context (${msg.retrievedChunks.length})`}
                            </span>
                            {isChunksOpen ? (
                              <ChevronUp className="w-3.5 h-3.5" />
                            ) : (
                              <ChevronDown className="w-3.5 h-3.5" />
                            )}
                          </button>

                          {isChunksOpen && (
                            <div className="mt-2.5 space-y-2">
                              {msg.retrievedChunks.map((chunk, cIdx) => (
                                <div
                                  key={chunk.id || cIdx}
                                  className="bg-[#F6F8F7] border-[1.5px] border-[#64748B] rounded-xl p-3 text-xs"
                                >
                                  <div className="flex items-center justify-between gap-2 mb-1 text-[11px]">
                                    <span className="font-mono font-semibold text-[#00684A]">
                                      {chunk.metadata?.citation ||
                                        `[${chunk.metadata?.collection}:${chunk.metadata?.docId}]`}
                                    </span>
                                    <span className="font-mono font-semibold text-[#00684A] bg-[#E3FCF7] border border-[#00684A] px-1.5 py-0.5 rounded">
                                      Similarity: {((chunk.similarity ?? 0) * 100).toFixed(1)}%
                                    </span>
                                  </div>
                                  <p className="text-slate-800 font-mono text-[11px] break-words leading-relaxed">
                                    {chunk.text}
                                  </p>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </>
                  )}
                </div>

                {isUser && (
                  <div className="w-8 h-8 rounded-xl bg-white border-[1.5px] border-[#64748B] flex items-center justify-center text-slate-700 shrink-0 mt-0.5">
                    <User className="w-4 h-4" />
                  </div>
                )}
              </div>
            );
          })}

          {isSending && (
            <div className="flex gap-3 justify-start">
              <div className="w-8 h-8 rounded-xl bg-[#E3FCF7] border-[1.5px] border-[#00684A] flex items-center justify-center text-[#00684A] shrink-0">
                <Bot className="w-4 h-4" />
              </div>
              <div className="bg-white border-[1.5px] border-[#64748B] rounded-2xl px-4 py-3 flex items-center gap-2 text-sm text-slate-700 shadow-xs">
                <Loader2 className="w-4 h-4 animate-spin text-[#00684A]" />
                <span>Retrieving ChromaDB vectors &amp; synthesizing grounded answer...</span>
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Starter Chips Strip */}
        {messages.length > 0 && starterQuestions?.length > 0 && (
          <div className="px-4 sm:px-6 py-2.5 border-t-[1.5px] border-slate-300 bg-[#F6F8F7] flex items-center gap-2 overflow-x-auto">
            {starterQuestions.map((q, idx) => (
              <button
                key={idx}
                type="button"
                disabled={isSending}
                onClick={() => onSendMessage(q)}
                className="text-xs whitespace-nowrap bg-white hover:bg-[#E3FCF7] border-[1.5px] border-[#64748B] hover:border-[#00684A] text-slate-800 px-3 py-1 rounded-lg transition shrink-0 font-medium"
              >
                {q}
              </button>
            ))}
          </div>
        )}

        {/* Input Bar */}
        <form
          onSubmit={handleSubmit}
          className="p-3 sm:p-4 border-t-[1.5px] border-[#64748B] bg-white flex items-end gap-2.5"
        >
          <textarea
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about counts, top-10 rankings, anomalies, or specific records..."
            disabled={isSending}
            className="flex-1 resize-none bg-[#F6F8F7] border-[1.5px] border-[#64748B] rounded-xl px-4 py-2.5 text-sm text-slate-900 placeholder-slate-500 focus:bg-white focus:outline-none focus:border-2 focus:border-[#00684A] disabled:opacity-60"
          />
          <button
            type="submit"
            disabled={!input.trim() || isSending}
            className="inline-flex items-center justify-center gap-1.5 bg-[#00684A] hover:bg-[#00523A] disabled:bg-slate-200 disabled:text-slate-500 disabled:border-[1.5px] disabled:border-[#64748B] text-white font-semibold px-4 py-2.5 rounded-xl transition shrink-0 shadow-xs"
          >
            <Send className="w-4 h-4" />
            <span className="hidden sm:inline text-sm">Send</span>
          </button>
        </form>
      </section>
    </div>
  );
}
