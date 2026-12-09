// Carga em degraus nas três aplicações ao mesmo tempo (modelo fechado: usuários virtuais).
import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE || 'http://localhost';

// 1 min baixa, 2 min média, 2 min alta, 1 min baixa = 6 min
const stages = [
  { duration: '1m', target: 2 },
  { duration: '2m', target: 8 },
  { duration: '2m', target: 16 },
  { duration: '1m', target: 2 },
];

export const options = {
  discardResponseBodies: true,
  scenarios: {
    cpu:    { executor: 'ramping-vus', startVUs: 2, stages, exec: 'cpu',    gracefulRampDown: '10s' },
    io:     { executor: 'ramping-vus', startVUs: 2, stages, exec: 'io',     gracefulRampDown: '10s' },
    memory: { executor: 'ramping-vus', startVUs: 2, stages, exec: 'memory', gracefulRampDown: '10s' },
  },
};

const params = (app) => ({ tags: { app }, timeout: '30s' });

export function cpu() {
  const r = http.get(`${BASE}:30081/primes/count?limit=2000000`, params('cpu'));
  check(r, { 'status 200': (x) => x.status === 200 }, { app: 'cpu' });
}

export function io() {
  // 2^14 = 16 KiB e 1 fsync por requisição: mantém o emptyDir bem abaixo de 2 GiB
  const r = http.post(`${BASE}:30082/write?valor=14`, null, params('io'));
  check(r, { 'status 200': (x) => x.status === 200 }, { app: 'io' });
}

export function memory() {
  const r = http.get(`${BASE}:30083/memory?valor=24`, params('memory'));
  check(r, { 'status 200': (x) => x.status === 200 }, { app: 'memory' });
}
