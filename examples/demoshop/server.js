'use strict';

const path = require('node:path');
const crypto = require('node:crypto');
const express = require('express');
const {
  SeverityNumber,
  SpanStatusCode,
  cartCounter,
  checkoutCounter,
  checkoutDuration,
  emitLog,
  shutdownTelemetry,
  tracer,
} = require('./telemetry');

const PRODUCTS = Object.freeze([
  { id: 'tea-gift', name: 'Cha Bagan Gift Box', description: 'Single-origin Sylhet tea in a reusable merchant box.', category: 'tea', merchant: 'Cha Bagan', priceBdt: 1250 },
  { id: 'jamdani-scarf', name: 'Jamdani Scarf', description: 'A light handwoven scarf from a Dhaka artisan collective.', category: 'textile', merchant: 'Bunon', priceBdt: 2800 },
  { id: 'terracotta-set', name: 'Terracotta Tea Set', description: 'Four cups and a pot made by Rajshahi craftspeople.', category: 'home', merchant: 'Mrittika', priceBdt: 1900 },
  { id: 'spice-box', name: 'Bangla Spice Box', description: 'Six pantry staples sourced from small producers.', category: 'food', merchant: 'Shad', priceBdt: 980 },
]);

const ALLOWED_FAULTS = new Set(['normal', 'exception', 'slow', 'downstream_timeout']);

function wait(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

function createDemoShop(options = {}) {
  const app = express();
  const cart = new Map();
  let faultMode = 'normal';
  const production = (options.nodeEnv || process.env.NODE_ENV || 'development') === 'production';
  const faultControlsEnabled = !production && (
    options.enableFaults === true || String(process.env.DEMOSHOP_ENABLE_FAULTS || '').toLowerCase() === 'true'
  );
  const faultToken = options.faultToken ?? process.env.DEMOSHOP_FAULT_TOKEN ?? '';

  app.disable('x-powered-by');
  app.use(express.json({ limit: '16kb', strict: true }));
  app.use(express.static(path.join(__dirname, 'public')));

  function cartView() {
    const items = [];
    let subtotalBdt = 0;
    for (const [productId, quantity] of cart.entries()) {
      const product = PRODUCTS.find((entry) => entry.id === productId);
      if (!product || quantity <= 0) continue;
      const lineTotalBdt = product.priceBdt * quantity;
      subtotalBdt += lineTotalBdt;
      items.push({ productId, name: product.name, quantity, lineTotalBdt });
    }
    return { items, subtotalBdt };
  }

  function requireFaultAccess(req, res, next) {
    if (!faultControlsEnabled) return res.status(403).json({ detail: 'Development fault controls are disabled.' });
    if (faultToken && req.get('X-Demo-Fault-Token') !== faultToken) {
      return res.status(401).json({ detail: 'A valid development fault token is required.' });
    }
    return next();
  }

  app.get('/health', (_req, res) => res.json({ status: 'ok', mode: faultMode }));
  app.get('/api/products', (_req, res) => res.json({ items: PRODUCTS }));

  app.post('/api/cart', (req, res) => {
    if (req.body?.clear === true) {
      cart.clear();
      cartCounter.add(1, { operation: 'clear' });
      return res.json(cartView());
    }
    const { productId, quantity } = req.body || {};
    const product = PRODUCTS.find((entry) => entry.id === productId);
    if (!product || !Number.isInteger(quantity) || quantity < 0 || quantity > 20) {
      return res.status(422).json({ detail: 'productId and an integer quantity from 0 to 20 are required.' });
    }
    if (quantity === 0) cart.delete(productId);
    else cart.set(productId, quantity);
    cartCounter.add(1, { operation: quantity === 0 ? 'remove' : 'set' });
    return res.json(cartView());
  });

  app.get('/api/dev/faults', requireFaultAccess, (_req, res) => res.json({ mode: faultMode }));
  app.post('/api/dev/faults', requireFaultAccess, (req, res) => {
    const mode = req.body?.mode;
    if (!ALLOWED_FAULTS.has(mode)) {
      return res.status(422).json({ detail: `mode must be one of: ${[...ALLOWED_FAULTS].join(', ')}` });
    }
    faultMode = mode;
    emitLog(SeverityNumber.INFO, 'INFO', 'DemoShop development fault mode changed', { 'demoshop.fault.mode': mode });
    return res.json({ mode: faultMode });
  });

  app.post('/api/checkout', async (_req, res) => {
    const startedAt = performance.now();
    const checkoutId = `checkout_${crypto.randomUUID()}`;
    let outcome = 'success';
    let statusCode = 201;

    try {
      const currentCart = cartView();
      if (currentCart.items.length === 0) {
        outcome = 'empty_cart';
        statusCode = 422;
        return res.status(statusCode).json({ detail: 'Add at least one item before checkout.' });
      }

      if (faultMode === 'slow') await wait(1400);
      if (faultMode === 'exception') {
        throw new Error('DemoShop development checkout exception');
      }

      await tracer.startActiveSpan('inventory.reserve', { attributes: { 'inventory.item_count': currentCart.items.length } }, async (span) => {
        await wait(15);
        span.end();
      });

      if (faultMode === 'downstream_timeout') {
        await tracer.startActiveSpan('payments-db.query', { attributes: { 'db.system.name': 'postgresql', 'server.address': 'payments-db' } }, async (span) => {
          await wait(350);
          const timeout = new Error('payments-db connection timed out');
          span.recordException(timeout);
          span.setStatus({ code: SpanStatusCode.ERROR, message: timeout.message });
          span.end();
        });
        outcome = 'downstream_timeout';
        statusCode = 504;
        emitLog(SeverityNumber.ERROR, 'ERROR', 'Checkout dependency timed out', {
          'checkout.id': checkoutId,
          'error.type': 'DependencyTimeout',
          'dependency.name': 'payments-db',
        });
        return res.status(statusCode).json({ detail: 'Payment dependency timed out.', checkoutId });
      }

      await tracer.startActiveSpan('payments.authorize', { attributes: { 'payment.provider': 'kolapata-pay', 'payment.amount_bdt': currentCart.subtotalBdt } }, async (span) => {
        await wait(25);
        span.end();
      });

      cart.clear();
      emitLog(SeverityNumber.INFO, 'INFO', 'Checkout completed', {
        'checkout.id': checkoutId,
        'checkout.item_count': currentCart.items.length,
        'checkout.amount_bdt': currentCart.subtotalBdt,
      });
      return res.status(statusCode).json({ checkoutId, status: 'authorized', amountBdt: currentCart.subtotalBdt });
    } catch (error) {
      outcome = 'application_exception';
      statusCode = 500;
      emitLog(SeverityNumber.ERROR, 'ERROR', 'Checkout failed with an application exception', {
        'checkout.id': checkoutId,
        'exception.type': error.name,
        'exception.message': error.message,
      });
      return res.status(statusCode).json({ detail: 'Checkout failed.', checkoutId });
    } finally {
      checkoutCounter.add(1, { outcome, 'http.response.status_code': statusCode });
      checkoutDuration.record(performance.now() - startedAt, { outcome, 'http.response.status_code': statusCode });
    }
  });

  app.use((error, _req, res, _next) => {
    emitLog(SeverityNumber.WARN, 'WARN', 'Rejected malformed request', { 'error.type': error.type || error.name });
    res.status(error.status || 400).json({ detail: 'Malformed request.' });
  });

  return app;
}

async function main() {
  const port = Number.parseInt(process.env.PORT || '3001', 10);
  const host = process.env.HOST || '127.0.0.1';
  const app = createDemoShop();
  const server = app.listen(port, host, () => {
    process.stdout.write(`DemoShop listening at http://${host}:${port}\n`);
  });

  async function stop(signal) {
    process.stdout.write(`DemoShop received ${signal}; shutting down.\n`);
    server.close(async () => {
      await shutdownTelemetry();
      process.exit(0);
    });
  }
  process.once('SIGINT', () => stop('SIGINT'));
  process.once('SIGTERM', () => stop('SIGTERM'));
}

if (require.main === module) main();

module.exports = { createDemoShop };
