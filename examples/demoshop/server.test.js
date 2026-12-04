'use strict';

process.env.OTEL_SDK_DISABLED = 'true';

const assert = require('node:assert/strict');
const { after, before, test } = require('node:test');
const { createDemoShop } = require('./server');

let server;
let baseUrl;

before(async () => {
  server = createDemoShop({ enableFaults: true }).listen(0, '127.0.0.1');
  await new Promise((resolve) => server.once('listening', resolve));
  const address = server.address();
  baseUrl = `http://127.0.0.1:${address.port}`;
});

after(async () => {
  await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
});

test('serves products and keeps fault controls opt-in', async () => {
  const products = await fetch(`${baseUrl}/api/products`).then((response) => response.json());
  assert.equal(products.items.length, 4);

  const locked = createDemoShop({ enableFaults: false }).listen(0, '127.0.0.1');
  await new Promise((resolve) => locked.once('listening', resolve));
  const address = locked.address();
  const response = await fetch(`http://127.0.0.1:${address.port}/api/dev/faults`);
  assert.equal(response.status, 403);
  await new Promise((resolve) => locked.close(resolve));
});

test('healthy checkout and controlled exception produce real HTTP outcomes', async () => {
  let response = await fetch(`${baseUrl}/api/cart`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ productId: 'tea-gift', quantity: 1 }),
  });
  assert.equal(response.status, 200);

  response = await fetch(`${baseUrl}/api/checkout`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
  assert.equal(response.status, 201);

  await fetch(`${baseUrl}/api/cart`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ productId: 'tea-gift', quantity: 1 }),
  });
  await fetch(`${baseUrl}/api/dev/faults`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode: 'exception' }),
  });
  response = await fetch(`${baseUrl}/api/checkout`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
  assert.equal(response.status, 500);
  assert.equal((await response.json()).detail, 'Checkout failed.');
});

test('rejects invalid cart and fault payloads', async () => {
  let response = await fetch(`${baseUrl}/api/cart`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ productId: 'missing', quantity: 1 }),
  });
  assert.equal(response.status, 422);
  response = await fetch(`${baseUrl}/api/dev/faults`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode: 'arbitrary' }),
  });
  assert.equal(response.status, 422);
});
