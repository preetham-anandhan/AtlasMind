import crypto from "node:crypto";
import { Router } from "express";
import { fetchAtlasData } from "../services/atlasFetcher.service.js";

const VALID_DOMAINS = new Set(["streaming", "ecommerce", "retail", "fintech", "healthcare", "saas"]);

/**
 * Create API router with injectable dependencies for clean testing.
 */
export function createApiRouter({
  atlasFetcher = fetchAtlasData,
  httpFetch = globalThis.fetch,
  ragEngineUrl = process.env.RAG_ENGINE_URL || "http://localhost:8001",
  maxDocsPerCollection = Number(process.env.MAX_DOCS_PER_COLLECTION || 2000),
} = {}) {
  const router = Router();
  const normalizedRagUrl = ragEngineUrl.replace(/\/+$/, "");

  router.get("/health", async (_req, res) => {
    try {
      const ragRes = await httpFetch(`${normalizedRagUrl}/health`, {
        signal: AbortSignal.timeout(5000),
      });
      const ragHealth = ragRes.ok ? await ragRes.json() : { status: "degraded" };
      res.json({
        status: "ok",
        gateway: "ok",
        ragEngine: ragHealth,
      });
    } catch (error) {
      res.status(200).json({
        status: "degraded",
        gateway: "ok",
        ragEngine: { status: "unreachable", error: error.message },
      });
    }
  });

  router.post("/ingest-uri", async (req, res) => {
    const { uri, domain, sessionId: providedSessionId } = req.body || {};

    if (!uri || typeof uri !== "string" || !uri.trim()) {
      return res.status(400).json({ error: "Please provide a valid MongoDB Atlas URI." });
    }

    const normalizedDomain = typeof domain === "string" ? domain.trim().toLowerCase() : "";
    if (!VALID_DOMAINS.has(normalizedDomain)) {
      return res.status(400).json({
        error: "Please select one of the 6 analysis domains (streaming, ecommerce, retail, fintech, healthcare, saas).",
      });
    }

    const sessionId =
      typeof providedSessionId === "string" && providedSessionId.trim()
        ? providedSessionId.trim()
        : crypto.randomUUID();

    try {
      const fetched = await atlasFetcher(uri.trim(), maxDocsPerCollection);

      const ragResponse = await httpFetch(`${normalizedRagUrl}/ingest`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sessionId,
          domain: normalizedDomain,
          databases: fetched.databases,
          documents: fetched.documents,
          staticSummary: fetched.staticSummary,
        }),
        signal: AbortSignal.timeout(180000),
      });

      const ragData = await ragResponse.json().catch(() => ({}));
      if (!ragResponse.ok) {
        return res.status(ragResponse.status).json({
          error: ragData.detail || ragData.error || "RAG Engine ingestion failed.",
        });
      }

      return res.json({
        sessionId,
        domain: ragData.domain || normalizedDomain,
        staticSummary: fetched.staticSummary,
        page2Data: ragData.page2Data || null,
        page3Data: ragData.page3Data || null,
        starterQuestions: ragData.starterQuestions || [],
        chunksIndexed: ragData.chunksIndexed || 0,
      });
    } catch (error) {
      const status = error.message?.includes("Invalid MongoDB URI") ? 400 : 500;
      return res.status(status).json({
        error: error.message || "Failed to connect and index MongoDB Atlas URI.",
      });
    }
  });

  router.post("/chat", async (req, res) => {
    const { sessionId, question, history = [] } = req.body || {};

    if (!sessionId || typeof sessionId !== "string") {
      return res.status(400).json({ error: "sessionId is required." });
    }
    if (!question || typeof question !== "string" || !question.trim()) {
      return res.status(400).json({ error: "question is required." });
    }

    try {
      const ragResponse = await httpFetch(`${normalizedRagUrl}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sessionId,
          question: question.trim(),
          history: Array.isArray(history) ? history : [],
        }),
        signal: AbortSignal.timeout(90000),
      });

      const ragData = await ragResponse.json().catch(() => ({}));
      if (!ragResponse.ok) {
        return res.status(ragResponse.status).json({
          error: ragData.detail || ragData.error || "RAG Engine chat failed.",
        });
      }

      return res.json(ragData);
    } catch (error) {
      return res.status(502).json({
        error: `Failed to reach RAG Engine: ${error.message}`,
      });
    }
  });

  return router;
}
