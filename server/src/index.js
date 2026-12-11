import "dotenv/config";
import cors from "cors";
import express from "express";
import { fileURLToPath } from "node:url";
import { createApiRouter } from "./routes/api.routes.js";

export function createApp(routeOptions = {}) {
  const app = express();
  const rawOrigin = (process.env.CLIENT_ORIGIN || "*").trim();

  let corsOriginOption = true;
  if (rawOrigin && rawOrigin !== "*") {
    const allowedSet = new Set(
      rawOrigin
        .split(",")
        .map((s) => s.trim().replace(/\/+$/, ""))
        .filter(Boolean)
    );
    allowedSet.add("http://localhost:5173");
    allowedSet.add("http://127.0.0.1:5173");

    corsOriginOption = (origin, callback) => {
      if (!origin) return callback(null, true);
      const normalized = origin.replace(/\/+$/, "");
      if (allowedSet.has(normalized)) return callback(null, true);
      return callback(new Error(`CORS blocked for origin: ${origin}`));
    };
  }

  app.use(
    cors({
      origin: corsOriginOption,
      credentials: true,
    })
  );
  app.use(express.json({ limit: "50mb" }));

  app.get("/", (_req, res) => {
    res.json({ status: "ok", service: "atlasmind-gateway" });
  });

  app.use("/api", createApiRouter(routeOptions));

  app.use((err, _req, res, _next) => {
    console.error("[AtlasMind Server Error]", err);
    res.status(err.status || 500).json({
      error: err.message || "Internal server error",
    });
  });

  return app;
}

const isMain = process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1];
if (isMain) {
  const port = Number(process.env.PORT || 5000);
  const app = createApp();
  app.listen(port, () => {
    console.log(`AtlasMind Express Gateway listening on http://localhost:${port}`);
  });
}
