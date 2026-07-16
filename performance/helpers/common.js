import http from "k6/http";
import { check } from "k6";

const predictionPayload = JSON.parse(open("../data/tabular_prediction.json"));
const deterministicJob = JSON.parse(open("../data/deterministic_job.json"));

export const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";
export const SECONDARY_URL = __ENV.SECONDARY_URL || "http://localhost:8001";
export const API_KEY = __ENV.API_KEY || "change-me-api-key";
export const ADMIN_API_KEY = __ENV.ADMIN_API_KEY || "change-me-admin-key";
export const PREDICTION_PAYLOAD = JSON.stringify(predictionPayload);
export const JOB_PAYLOAD = JSON.stringify(deterministicJob);

export function headers(apiKey = API_KEY) {
  return { "Content-Type": "application/json", "X-API-Key": apiKey };
}

export function requestUrl(baseUrl, path) {
  return `${baseUrl.replace(/\/$/, "")}${path}`;
}

export function checked(response, name, predicate) {
  return check(response, { [name]: predicate });
}

export function prediction(baseUrl = BASE_URL, apiKey = API_KEY) {
  return http.post(requestUrl(baseUrl, "/v1/predictions"), PREDICTION_PAYLOAD, {
    headers: headers(apiKey),
  });
}

export function readiness(baseUrl = BASE_URL) {
  return http.get(requestUrl(baseUrl, "/v1/health/ready"));
}

export function roundRobinUrl() {
  return (__ITER + __VU) % 2 === 0 ? BASE_URL : SECONDARY_URL;
}
