'use strict';

const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const http = require('node:http');
const { after, before, test } = require('node:test');

const received = new Map();
const fakeKey = `ph_live_${'a'.repeat(43)}`;
let gateway;
let gatewayUrl;
let app;
const appPort = 33001;

function listen(server) {
  return new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
}

async function waitFor(predicate, timeoutMs, description) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await predicate()) return;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error(`Timed out waiting for ${description}; received ${[...received.keys()].join(', ') || 'nothing'}`);
}

before(async () => {
  gateway = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (chunk) => chunks.push(chunk));
    req.on('end', () => {
      received.set(req.url, {
        authorization: req.headers.authorization,
        contentType: req.headers['content-type'],
        length: Buffer.concat(chunks).length,
      });
      res.writeHead(200, { 'Content-Type': 'application/x-protobuf' });
      res.end();
    });
  });
  await listen(gateway);
  gatewayUrl = `http://127.0.0.1:${gateway.address().port}`;

  app = spawn(process.execPath, ['server.js'], {
    cwd: __dirname,
    env: {
      ...process.env,
      HOST: '127.0.0.1',
      PORT: String(appPort),
      PROHORI_API_KEY: fakeKey,
      OTEL_EXPORTER_OTLP_ENDPOINT: gatewayUrl,
      OTEL_METRIC_EXPORT_INTERVAL: '1000',
      DEMOSHOP_ENABLE_FAULTS: 'true',
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  await waitFor(async () => {
    try { return (await fetch(`http://127.0.0.1:${appPort}/health`)).ok; } catch (_error) { return false; }
  }, 8000, 'DemoShop readiness');
});

after(async () => {
  if (app && app.exitCode === null) {
    app.kill('SIGTERM');
    await new Promise((resolve) => app.once('exit', resolve));
  }
  if (gateway) await new Promise((resolve) => gateway.close(resolve));
});

test('exports authenticated protobuf metrics, logs, and traces', async () => {
  await fetch(`http://127.0.0.1:${appPort}/api/cart`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ productId: 'tea-gift', quantity: 1 }),
  });
  const checkout = await fetch(`http://127.0.0.1:${appPort}/api/checkout`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}',
  });
  assert.equal(checkout.status, 201);

  await waitFor(
    () => ['/v1/metrics', '/v1/logs', '/v1/traces'].every((path) => received.has(path)),
    12000,
    'all three OTLP signals',
  );

  for (const path of ['/v1/metrics', '/v1/logs', '/v1/traces']) {
    const request = received.get(path);
    assert.equal(request.authorization, `Bearer ${fakeKey}`);
    assert.match(request.contentType, /application\/x-protobuf/);
    assert.ok(request.length > 0, `${path} body should not be empty`);
  }
});
