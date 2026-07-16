import http from "k6/http";
import { checked, BASE_URL, API_KEY, JOB_PAYLOAD, requestUrl, headers } from "../helpers/common.js";
import { arrivalProfile, thresholds } from "../helpers/profiles.js";

export const options = { ...arrivalProfile(2, "5m", 20), thresholds: thresholds(1000) };

export default function () {
  const submitted = http.post(requestUrl(BASE_URL, "/v1/jobs"), JOB_PAYLOAD, { headers: headers(API_KEY) });
  checked(submitted, "job submitted", (res) => res.status === 202);
  if (submitted.status !== 202) return;

  const jobId = submitted.json("job_id");
  for (let attempt = 0; attempt < 10; attempt += 1) {
    const status = http.get(requestUrl(BASE_URL, `/v1/jobs/${jobId}`), { headers: headers(API_KEY) });
    if (status.status !== 200) {
      checked(status, "job status read succeeded", (res) => res.status === 200);
      return;
    }
    const value = status.json("status");
    if (["succeeded", "failed", "cancelled"].includes(value)) {
      checked(status, "job reached terminal state", (res) => res.status === 200 && value === "succeeded");
      if (value === "succeeded") {
        const result = http.get(requestUrl(BASE_URL, `/v1/jobs/${jobId}/result`), { headers: headers(API_KEY) });
        checked(result, "job result read succeeded", (res) => res.status === 200);
      }
      return;
    }
  }
  checked(submitted, "job completed within polling bound", () => false);
}
