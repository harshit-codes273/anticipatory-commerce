import http from "node:http";
import { defineConfig } from "@lovable.dev/vite-tanstack-config";
import type { Plugin } from "vite";

function pythonApiProxyPlugin(): Plugin {
  return {
    name: "python-api-proxy",
    apply: "serve",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (!req.url || !req.url.startsWith("/api")) {
          return next();
        }
        const upstream = http.request(
          {
            host: "127.0.0.1",
            port: 8000,
            path: req.url,
            method: req.method,
            headers: {
              ...req.headers,
              host: "127.0.0.1:8000",
            },
          },
          (upRes) => {
            res.statusCode = upRes.statusCode ?? 502;
            for (const [k, v] of Object.entries(upRes.headers)) {
              if (v !== undefined) res.setHeader(k, v);
            }
            upRes.pipe(res);
          }
        );
        upstream.on("error", (err) => {
          if (!res.headersSent) {
            res.statusCode = 502;
            res.setHeader("Content-Type", "application/json");
            res.end(JSON.stringify({ error: `Python backend unreachable: ${err.message}` }));
          }
        });
        req.pipe(upstream);
      });
    },
  };
}

export default defineConfig({
  plugins: [pythonApiProxyPlugin()],
  tanstackStart: {
    server: { entry: "server" },
  },
  vite: {
    server: {
      proxy: {
        "/api": {
          target: "http://127.0.0.1:8000",
          changeOrigin: true,
        },
      },
    },
  },
});
