// Teste de carga do SIG-Log Track. Uso: k6 run -e CENARIO=smoke|load|stress scripts/load/k6_sensor.js
import http from "k6/http";
import { check, sleep } from "k6";

const BASE = __ENV.BASE_URL || "http://localhost:8003";
const CHAVE = __ENV.DEVICE_API_KEY || "troque-esta-chave";
const CHAVE_SQUAD = __ENV.SQUAD_API_KEY || "dev-track";
const SENSORES = 50;

// Metas em docs/10_load_test.md
const CENARIOS = {
  smoke: { cenario: { executor: "constant-vus", vus: 1, duration: "30s" }, p95: 300, erros: 0.01 },
  load: { cenario: { executor: "constant-vus", vus: 50, duration: "2m" }, p95: 300, erros: 0.01 },
  stress: {
    cenario: {
      executor: "ramping-vus",
      startVUs: 0,
      stages: [
        { duration: "30s", target: 50 },
        { duration: "30s", target: 200 },
        { duration: "30s", target: 200 },
        { duration: "30s", target: 0 },
      ],
    },
    p95: 800,
    erros: 0.05,
  },
};
const c = CENARIOS[__ENV.CENARIO || "smoke"];

export const options = {
  scenarios: { leituras: c.cenario },
  thresholds: {
    http_req_failed: [`rate<${c.erros}`],
    http_req_duration: [`p(95)<${c.p95}`],
  },
  summaryTrendStats: ["avg", "p(95)", "p(99)", "max"],
};

const json = { headers: { "Content-Type": "application/json", "X-Device-Key": CHAVE } };

export function setup() {
  for (let i = 0; i < SENSORES; i++) {
    http.post(`${BASE}/devices`, JSON.stringify({
      deviceId: `LOAD-${i}`, shipmentId: `CRG-LOAD-${i}`, tipoCarga: "VACINA",
    }), { headers: { "Content-Type": "application/json", "X-API-Key": CHAVE_SQUAD } });
  }
}

export default function () {
  const i = Math.floor(Math.random() * SENSORES);
  const r = http.post(`${BASE}/sensor-readings`, JSON.stringify({
    deviceId: `LOAD-${i}`,
    temperatura: 5 + Math.random() * 2,
    umidade: 60,
    bateria: 90,
    latitude: -8.05 + Math.random() / 100,
    longitude: -34.9 + Math.random() / 100,
  }), json);
  check(r, { "202": (res) => res.status === 202 });
  sleep(1); // cada VU = um sensor enviando ~1 leitura por segundo
}
