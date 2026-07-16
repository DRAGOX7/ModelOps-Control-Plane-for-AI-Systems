import { checked, prediction, readiness, BASE_URL, API_KEY } from "../helpers/common.js";
import { arrivalProfile, thresholds } from "../helpers/profiles.js";

export const options = { ...arrivalProfile(5, "30m", 30), thresholds: thresholds(1000) };

export default function () {
  const response = __ITER % 10 === 0 ? readiness(BASE_URL) : prediction(BASE_URL, API_KEY);
  checked(response, "soak request succeeded", (res) => res.status === 200);
}
