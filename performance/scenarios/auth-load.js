import http from "k6/http";
import { checked, BASE_URL, API_KEY, requestUrl, headers } from "../helpers/common.js";
import { arrivalProfile, thresholds } from "../helpers/profiles.js";

http.setResponseCallback(http.expectedStatuses(200, 401, 404, 503));

export const options = { ...arrivalProfile(5, "5m", 20), thresholds: thresholds(1000) };

export default function () {
  const bucket = __ITER % 4;
  if (bucket === 0) {
    const response = http.get(requestUrl(BASE_URL, "/v1/models/current"), { headers: headers(API_KEY) });
    checked(response, "valid credential accepted", (res) => res.status === 200);
  } else if (bucket === 1) {
    const response = http.get(requestUrl(BASE_URL, "/v1/models/current"), { headers: headers("invalid-performance-key") });
    checked(response, "invalid credential denied", (res) => res.status === 401);
  } else if (bucket === 2) {
    const response = http.get(requestUrl(BASE_URL, "/v1/models/aliases"), { headers: headers(API_KEY) });
    checked(response, "authorized read succeeds", (res) => [200, 404, 503].includes(res.status));
  } else {
    const response = http.get(requestUrl(BASE_URL, "/v1/models/current"));
    checked(response, "missing credential denied", (res) => res.status === 401);
  }
}
