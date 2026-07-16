import http from "k6/http";
import { checked, prediction, BASE_URL, API_KEY, requestUrl, headers } from "../helpers/common.js";
import { thresholds } from "../helpers/profiles.js";

export const options = { vus: 1, iterations: 2, thresholds: thresholds(8000) };

export default function () {
  let response = http.get(requestUrl(BASE_URL, "/v1/health"));
  checked(response, "health is ok", (res) => res.status === 200);
  response = http.get(requestUrl(BASE_URL, "/v1/metadata"));
  checked(response, "metadata is ok", (res) => res.status === 200);
  response = http.get(requestUrl(BASE_URL, "/v1/models/current"), { headers: headers(API_KEY) });
  checked(response, "current model is ok", (res) => res.status === 200);
  response = prediction(BASE_URL, API_KEY);
  checked(response, "prediction is ok", (res) => res.status === 200);
}
