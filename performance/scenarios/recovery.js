import { checked, prediction, readiness, BASE_URL, API_KEY } from "../helpers/common.js";
import { arrivalProfile, thresholds } from "../helpers/profiles.js";

export const options = { ...arrivalProfile(5, "3m", 20), thresholds: thresholds(1500) };

export default function () {
  const response = __ITER % 5 === 0 ? readiness(BASE_URL) : prediction(BASE_URL, API_KEY);
  checked(response, "recovery request succeeded", (res) => res.status === 200);
}
