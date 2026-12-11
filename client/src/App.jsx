import React, { useState } from "react";
import LeftSidebar from "./components/LeftSidebar.jsx";
import Page1Overview from "./components/Page1Overview.jsx";
import Page2Intelligence from "./components/Page2Intelligence.jsx";
import Page3RiskRadar from "./components/Page3RiskRadar.jsx";
import Page4Chatbot from "./components/Page4Chatbot.jsx";
import UriLandingBox from "./components/UriLandingBox.jsx";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://localhost:5000").replace(/\/+$/, "");

export default function App() {
  const [sessionId, setSessionId] = useState(null);
  const [domain, setDomain] = useState(null);
  const [activePage, setActivePage] = useState("overview");

  const [staticSummary, setStaticSummary] = useState(null);
  const [page2Data, setPage2Data] = useState(null);
  const [page3Data, setPage3Data] = useState(null);
  const [starterQuestions, setStarterQuestions] = useState([]);
  const [chunksIndexed, setChunksIndexed] = useState(0);
  const [messages, setMessages] = useState([]);

  const [isIndexing, setIsIndexing] = useState(false);
  const [indexCompleted, setIndexCompleted] = useState(false);
  const [connectError, setConnectError] = useState("");
  const [isSending, setIsSending] = useState(false);

  const handleConnect = async (uri, selectedDomain) => {
    setConnectError("");
    setStarterQuestions([]);
    setMessages([]);
    setIsIndexing(true);
    setIndexCompleted(false);

    try {
      const response = await fetch(`${API_BASE_URL}/api/ingest-uri`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ uri, domain: selectedDomain }),
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || `Failed to analyze database (HTTP ${response.status})`);
      }

      setIndexCompleted(true);
      setTimeout(() => {
        setSessionId(data.sessionId);
        setDomain(data.domain || selectedDomain);
        setStaticSummary(data.staticSummary || null);
        setPage2Data(data.page2Data || null);
        setPage3Data(data.page3Data || null);
        setStarterQuestions(data.starterQuestions || []);
        setChunksIndexed(data.chunksIndexed || 0);
        setMessages([]);
        setActivePage("overview");
        setIsIndexing(false);
        setIndexCompleted(false);
      }, 400);
    } catch (err) {
      setConnectError(err.message || "Unable to connect to AtlasMind server.");
      setIsIndexing(false);
      setIndexCompleted(false);
    }
  };

  const handleSendMessage = async (question) => {
    if (!sessionId || !question.trim() || isSending) return;

    const userMsg = { role: "user", content: question };
    const nextHistory = [...messages, userMsg].map((m) => ({
      role: m.role,
      content: m.content,
    }));

    setMessages((prev) => [...prev, userMsg]);
    setIsSending(true);

    try {
      const response = await fetch(`${API_BASE_URL}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sessionId,
          question,
          history: nextHistory.slice(-7, -1),
        }),
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || `Chat request failed (HTTP ${response.status})`);
      }

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer || "No response received.",
          sources: data.sources || [],
          retrievedChunks: data.retrievedChunks || [],
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: err.message || "Something went wrong while answering your question.",
          isError: true,
        },
      ]);
    } finally {
      setIsSending(false);
    }
  };

  const handleNewConnection = () => {
    setSessionId(null);
    setDomain(null);
    setStaticSummary(null);
    setPage2Data(null);
    setPage3Data(null);
    setStarterQuestions([]);
    setChunksIndexed(0);
    setMessages([]);
    setConnectError("");
    setActivePage("overview");
  };

  if (!sessionId) {
    return (
      <UriLandingBox
        onConnect={handleConnect}
        isLoading={isIndexing}
        error={connectError}
        completed={indexCompleted}
      />
    );
  }

  return (
    <div className="min-h-screen bg-[#F6F8F7] text-[#0F172A]">
      <LeftSidebar
        activePage={activePage}
        onSelectPage={setActivePage}
        domain={domain}
        staticSummary={staticSummary}
        chunksIndexed={chunksIndexed}
        onNewConnection={handleNewConnection}
      />

      <main className="md:pl-[240px] pt-14 md:pt-0 min-h-screen">
        <div className="max-w-[1360px] mx-auto px-4 sm:px-6 lg:px-8 py-6">
          {activePage === "overview" && (
            <Page1Overview staticSummary={staticSummary} chunksIndexed={chunksIndexed} />
          )}
          {activePage === "intelligence" && (
            <Page2Intelligence page2Data={page2Data} />
          )}
          {activePage === "risk" && (
            <Page3RiskRadar page3Data={page3Data} />
          )}
          {activePage === "chat" && (
            <Page4Chatbot
              domain={domain}
              staticSummary={staticSummary}
              chunksIndexed={chunksIndexed}
              starterQuestions={starterQuestions}
              messages={messages}
              isSending={isSending}
              onSendMessage={handleSendMessage}
            />
          )}
        </div>
      </main>
    </div>
  );
}
