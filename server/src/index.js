import "dotenv/config";
import cors from "cors";
import express from "express";
import { fileURLToPath } from "node:url";
import { createApiRouter } from "./routes/api.routes.js";

export function createApp(routeOptions = {}) {
  const app = express();
  const allowedOrigin = process.env.CLIENT_ORIGIN || "*";

  app.use(
    cors({
      origin: allowedOrigin === "*" ? true : allowedOrigin.split(",").map((s) => s.trim()),
      credentials: true,
    })
  );
  app.use(express.json({ limit: "50mb" }));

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
