// BOYZ N THE HOOD — server.
//
// Deliberately small: static files plus the points API, one process, one SQLite
// file. The game itself is plain ES modules with no build step, so `web/` is
// served exactly as it sits in the repo — what you edit is what the browser
// runs, locally and in production alike.

import 'dotenv/config';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import Fastify from 'fastify';
import cors from '@fastify/cors';
import fastifyStatic from '@fastify/static';
import boyzRoutes from './routes/boyz.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const webRoot = process.env.WEB_ROOT || path.join(__dirname, '..', '..', 'web');

const fastify = Fastify({ logger: true });

await fastify.register(cors, { origin: true });

// No-cache on the app shell and the game code, so a redeploy reaches returning
// players immediately — the browser still revalidates cheaply via ETag/304.
// Without this, phones keep running a stale game.js for days after a deploy.
// Everything else (images, fonts) caches normally.
await fastify.register(fastifyStatic, {
  root: webRoot,
  index: 'index.html',
  cacheControl: false,
  setHeaders(res, filePath) {
    if (/\.(html|js|css)$/i.test(filePath)) {
      res.setHeader('Cache-Control', 'no-cache, must-revalidate');
    } else {
      res.setHeader('Cache-Control', 'public, max-age=86400');
    }
  },
});

// The points API. Routes inside are declared relative ('/api/event'), so the
// same plugin can be mounted at the root here or under a prefix when this game
// shares a host with another one.
await fastify.register(boyzRoutes);

fastify.get('/health', async () => ({ status: 'ok', service: 'boyz' }));

const port = Number(process.env.PORT || 3000);
const host = process.env.HOST || '0.0.0.0';
await fastify.listen({ port, host });
fastify.log.info(`BOYZ serving ${webRoot} on ${host}:${port}`);
