import { checked, prediction, roundRobinUrl, readiness } from "../helpers/common.js";
import { arrivalProfile, thresholds } from "../helpers/profiles.js";

export const options = { ...arrivalProfile(10, "5m", 50), thresholds: thresholds(1000) };

export default function () {
  const baseUrl = roundRobinUrl();
  const response = __ITER % 10 === 0 ? readiness(baseUrl) : prediction(baseUrl);
  checked(response, "replica request succeeded", (res) => res.status === 200);
}
