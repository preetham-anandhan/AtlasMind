import assert from "node:assert/strict";
import { after, before, describe, it } from "node:test";
import { createApp } from "../src/index.js";
import {
  inferFieldTypes,
  parseDatabaseFromUri,
  serializeBsonValue,
} from "../src/services/atlasFetcher.service.js";

describe("atlasFetcher utilities", () => {
  it("parses explicit database name from URI path", () => {
    assert.equal(
      parseDatabaseFromUri("mongodb+srv://user:pass@cluster0.mongodb.net/sample_mflix?retryWrites=true"),
      "sample_mflix"
    );
    assert.equal(parseDatabaseFromUri("mongodb+srv://user:pass@cluster0.mongodb.net/"), null);
  });

  it("serializes BSON-like types cleanly", () => {
    const dt = new Date("2026-01-01T00:00:00.000Z");
    const serialized = serializeBsonValue({
      _id: { _bsontype: "ObjectId", toString: () => "66a1b2c3" },
      createdAt: dt,
      amount: { _bsontype: "Decimal128", toString: () => "49.99" },
      tags: ["sci-fi", "thriller"],
    });
    assert.deepEqual(serialized, {
      _id: "66a1b2c3",
      createdAt: "2026-01-01T00:00:00.000Z",
      amount: 49.99,
      tags: ["sci-fi", "thriller"],
    });
  });

  it("infers field types across documents", () => {
    const fields = inferFieldTypes([
      { _id: "1", title: "Inception", views: 100, active: true },
      { _id: "2", title: "Dune", views: 200, tags: ["scifi"] },
    ]);
    const map = Object.fromEntries(fields.map((f) => [f.name, f.types]));
    assert.deepEqual(map.title, ["string"]);
    assert.deepEqual(map.views, ["number"]);
    assert.deepEqual(map.active, ["boolean"]);
    assert.deepEqual(map.tags, ["array"]);
  });
});

describe("API routes", () => {
  let server;
  let baseUrl;

  before(async () => {
    const mockFetcher = async (uri) => {
      if (!uri.startsWith("mongodb")) throw new Error("Invalid MongoDB URI");
      return {
        databases: ["sample_mflix"],
        documents: [
          {
            database: "sample_mflix",
            collection: "movies",
            document: { _id: "m1", title: "Inception", views: 1420 },
          },
        ],
        staticSummary: {
          databaseCount: 1,
          totalCollections: 1,
          totalDocuments: 1,
          fetchedDocuments: 1,
          databases: [
            {
              name: "sample_mflix",
              collections: [
                {
                  name: "movies",
                  rowCount: 1,
                  fetchedCount: 1,
                  fields: [{ name: "title", types: ["string"] }],
                  sampleRecords: [{ _id: "m1", title: "Inception", views: 1420 }],
                },
              ],
            },
          ],
          topRecords: [{ _database: "sample_mflix", _collection: "movies", _id: "m1", title: "Inception", views: 1420 }],
        },
      };
    };

    const mockHttpFetch = async (url, opts) => {
      if (url.endsWith("/health")) {
        return new Response(JSON.stringify({ status: "ok", chromaCount: 4 }), { status: 200 });
      }
      if (url.endsWith("/ingest")) {
        const body = JSON.parse(opts.body);
        return new Response(
          JSON.stringify({
            sessionId: body.sessionId,
            domain: body.domain,
            chunksIndexed: 3,
            starterQuestions: ["Q1", "Q2", "Q3", "Q4"],
            page2Data: { title: "Hub", slices: { ALL: { kpis: [] } } },
            page3Data: { title: "Radar", kpis: [], anomalies: [] },
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/chat")) {
        return new Response(
          JSON.stringify({
            answer: "Inception has 1420 views [movies:m1].",
            sources: ["[movies:m1]"],
            retrievedChunks: [],
          }),
          { status: 200 }
        );
      }
      return new Response("Not Found", { status: 404 });
    };

    const app = createApp({
      atlasFetcher: mockFetcher,
      httpFetch: mockHttpFetch,
      ragEngineUrl: "http://mock-rag:8001",
    });
    await new Promise((resolve) => {
      server = app.listen(0, () => {
        baseUrl = `http://127.0.0.1:${server.address().port}`;
        resolve();
      });
    });
  });

  after(async () => {
    await new Promise((resolve) => server.close(resolve));
  });

  it("GET /api/health proxies RAG health", async () => {
    const res = await fetch(`${baseUrl}/api/health`);
    assert.equal(res.status, 200);
    const data = await res.json();
    assert.equal(data.status, "ok");
    assert.equal(data.ragEngine.chromaCount, 4);
  });

  it("POST /api/ingest-uri fetches Atlas data and forwards domain to RAG engine", async () => {
    const res = await fetch(`${baseUrl}/api/ingest-uri`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        uri: "mongodb+srv://user:pass@cluster.mongodb.net/sample_mflix",
        domain: "streaming",
      }),
    });
    assert.equal(res.status, 200);
    const data = await res.json();
    assert.ok(data.sessionId);
    assert.equal(data.domain, "streaming");
    assert.equal(data.chunksIndexed, 3);
    assert.equal(data.staticSummary.totalDocuments, 1);
    assert.equal(data.starterQuestions.length, 4);
    assert.ok(data.page2Data);
    assert.ok(data.page3Data);
  });

  it("POST /api/ingest-uri accepts saas domain", async () => {
    const res = await fetch(`${baseUrl}/api/ingest-uri`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        uri: "mongodb+srv://user:pass@cluster.mongodb.net/saas_db",
        domain: "saas",
      }),
    });
    assert.equal(res.status, 200);
    const data = await res.json();
    assert.equal(data.domain, "saas");
  });

  it("POST /api/ingest-uri rejects missing or invalid domain", async () => {
    const res = await fetch(`${baseUrl}/api/ingest-uri`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        uri: "mongodb+srv://user:pass@cluster.mongodb.net/sample_mflix",
        domain: "unknown_domain",
      }),
    });
    assert.equal(res.status, 400);
  });

  it("POST /api/chat proxies chat request", async () => {
    const res = await fetch(`${baseUrl}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sessionId: "s1", question: "Top movie?", history: [] }),
    });
    assert.equal(res.status, 200);
    const data = await res.json();
    assert.match(data.answer, /Inception/);
  });
});
