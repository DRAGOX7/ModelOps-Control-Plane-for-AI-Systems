import http from "k6/http";
import { check } from "k6";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";
const API_KEY = __ENV.API_KEY || "change-me-api-key";

const predictionPayload = JSON.stringify({
  "mean radius": 17.99,
  "mean texture": 10.38,
  "mean perimeter": 122.8,
  "mean area": 1001.0,
  "mean smoothness": 0.1184,
  "mean compactness": 0.2776,
  "mean concavity": 0.3001,
  "mean concave points": 0.1471,
  "mean symmetry": 0.2419,
  "mean fractal dimension": 0.07871,
  "radius error": 1.095,
  "texture error": 0.9053,
  "perimeter error": 8.589,
  "area error": 153.4,
  "smoothness error": 0.006399,
  "compactness error": 0.04904,
  "concavity error": 0.05373,
  "concave points error": 0.01587,
  "symmetry error": 0.03003,
  "fractal dimension error": 0.006193,
  "worst radius": 25.38,
  "worst texture": 17.33,
  "worst perimeter": 184.6,
  "worst area": 2019.0,
  "worst smoothness": 0.1622,
  "worst compactness": 0.6656,
  "worst concavity": 0.7119,
  "worst concave points": 0.2654,
  "worst symmetry": 0.4601,
  "worst fractal dimension": 0.1189,
});

export const options = {
  vus: 1,
  iterations: 2,
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<8000"],
  },
};

export default function () {
  let response = http.get(`${BASE_URL}/v1/health`);
  check(response, {
    "health is ok": (res) => res.status === 200 && res.json("status") === "ok",
  });

  response = http.get(`${BASE_URL}/v1/metadata`);
  check(response, {
    "metadata is ok": (res) =>
      res.status === 200 && res.json("api_version") === "v1",
  });

  const headers = {
    "Content-Type": "application/json",
    "X-API-Key": API_KEY,
  };

  response = http.get(`${BASE_URL}/v1/models/current`, { headers });
  check(response, {
    "current model is ok": (res) =>
      res.status === 200 && res.json("model_name") === "baseline-classifier",
  });

  response = http.post(`${BASE_URL}/v1/predictions`, predictionPayload, {
    headers,
  });
  check(response, {
    "prediction is ok": (res) =>
      res.status === 200 && typeof res.json("prediction") === "number",
  });
}
