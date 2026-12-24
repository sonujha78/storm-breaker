import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://haproxy:8080';
const DURATION = __ENV.DURATION || '1m';

const load = (exec, rate) => ({
  executor: 'constant-arrival-rate', exec, rate, timeUnit: '1s',
  duration: DURATION, preAllocatedVUs: 20, maxVUs: 1000,
});

export const options = {
  scenarios: { browse: load('browse', Number(__ENV.BROWSE_RATE || 800)), checkout: load('checkout', 10) },
  thresholds: {
    'http_req_failed{scenario:browse}': ['rate<0.001'],
    'http_req_duration{scenario:browse}': ['p(95)<200'],
    'http_req_failed{scenario:checkout}': ['rate<0.005'],
    'http_req_duration{scenario:checkout}': ['p(95)<800'],
  },
};

const productId = () => Math.floor(Math.random() * 100) + 1;

export function browse() {
  const r = http.get(`${BASE}/products/${productId()}`, { timeout: '10s' });
  check(r, { 'browse 200': (res) => res.status === 200 });
}

export function checkout() {
  const r = http.post(`${BASE}/orders`,
    JSON.stringify({ product_id: productId(), quantity: 1 }),
    { headers: { 'Content-Type': 'application/json' }, timeout: '10s' });
  check(r, { 'checkout 201': (res) => res.status === 201 });
}
