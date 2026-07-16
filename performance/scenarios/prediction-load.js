import { checked, prediction, BASE_URL, API_KEY } from "../helpers/common.js";
import { arrivalProfile, thresholds } from "../helpers/profiles.js";

export const options = { ...arrivalProfile(20, "5m", 100), thresholds: thresholds(1000) };

export default function () {
  checked(prediction(BASE_URL, API_KEY), "prediction succeeded", (res) => res.status === 200);
}
