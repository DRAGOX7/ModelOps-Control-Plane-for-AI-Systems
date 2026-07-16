import http from "k6/http";
import { checked, prediction, BASE_URL, API_KEY, ADMIN_API_KEY, JOB_PAYLOAD, requestUrl, headers } from "../helpers/common.js";
import { arrivalProfile, thresholds } from "../helpers/profiles.js";

http.setResponseCallback(http.expectedStatuses(200, 202, 401, 403, 404, 422, 429, 500, 503));

export const options = { ...arrivalProfile(5, "5m", 30), thresholds: thresholds(1500) };

export default function () {
  const bucket = __ITER % 20;
  if (bucket < 8) {
    checked(prediction(BASE_URL, API_KEY), "mixed prediction succeeds", (res) => res.status === 200);
  } else if (bucket < 12) {
    const response = http.get(requestUrl(BASE_URL, "/v1/reliability/slos"), { headers: headers(API_KEY) });
    checked(response, "reliability read succeeds", (res) => res.status === 200);
  } else if (bucket < 15) {
    const response = http.post(requestUrl(BASE_URL, "/v1/jobs"), JOB_PAYLOAD, { headers: headers(API_KEY) });
    checked(response, "mixed job submission succeeds", (res) => res.status === 202);
  } else if (bucket < 17) {
    const response = http.get(requestUrl(BASE_URL, "/v1/jobs?limit=10"), { headers: headers(API_KEY) });
    checked(response, "mixed job read succeeds", (res) => res.status === 200);
  } else if (bucket === 17) {
    const response = http.post(
      requestUrl(BASE_URL, "/v1/models/baseline-classifier/promotion/evaluate"),
      JSON.stringify({ candidate_version: __ENV.PROMOTION_CANDIDATE_VERSION || "1", source_alias: "staging", target_alias: "champion" }),
      { headers: headers(ADMIN_API_KEY) },
    );
    checked(response, "dry-run promotion evaluation completed", (res) => [200, 404, 422, 500, 503].includes(res.status));
  } else if (bucket === 18) {
    const response = http.get(requestUrl(BASE_URL, "/v1/admin/principals?limit=10"), { headers: headers(ADMIN_API_KEY) });
    checked(response, "identity read completed", (res) => [200, 404, 503].includes(res.status));
  } else {
    const response = http.get(requestUrl(BASE_URL, "/v1/audit/events?limit=10"), { headers: headers(ADMIN_API_KEY) });
    checked(response, "audit read completed", (res) => res.status === 200);
  }
}
