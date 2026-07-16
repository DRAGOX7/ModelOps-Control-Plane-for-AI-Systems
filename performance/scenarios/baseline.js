import http from "k6/http";
import { checked, prediction, BASE_URL, API_KEY, requestUrl, headers, PREDICTION_PAYLOAD } from "../helpers/common.js";
import { arrivalProfile, thresholds } from "../helpers/profiles.js";

export const options = { ...arrivalProfile(3, "5m", 20), thresholds: thresholds(1000) };

export default function () {
  const bucket = __ITER % 20;
  if (bucket < 14) {
    checked(prediction(BASE_URL, API_KEY), "prediction succeeded", (res) => res.status === 200);
  } else if (bucket < 17) {
    const body = JSON.stringify({ records: [JSON.parse(PREDICTION_PAYLOAD), JSON.parse(PREDICTION_PAYLOAD)] });
    const response = http.post(requestUrl(BASE_URL, "/v1/predictions/batch"), body, { headers: headers(API_KEY) });
    checked(response, "batch succeeded", (res) => res.status === 200);
  } else if (bucket < 19) {
    const response = http.get(requestUrl(BASE_URL, "/v1/monitoring/predictions/summary"), { headers: headers(API_KEY) });
    checked(response, "monitoring read succeeded", (res) => res.status === 200);
  } else {
    checked(http.get(requestUrl(BASE_URL, "/v1/health/ready")), "readiness succeeded", (res) => res.status === 200);
  }
}
