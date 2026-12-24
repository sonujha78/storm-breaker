import http from 'k6/http';

export const options = {
  scenarios: { hot: { executor: 'constant-arrival-rate', rate: 200, timeUnit: '1s',
    duration: '1m', preAllocatedVUs: 50, maxVUs: 300 } },
  thresholds: { http_req_duration: ['p(95)<200'], http_req_failed: ['rate<0.001'] },
};

export default function () {
  http.get((__ENV.URL || 'http://haproxy:8080') + '/products/1', { timeout: '10s' });
}
