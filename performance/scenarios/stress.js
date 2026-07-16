import { checked, prediction, BASE_URL, API_KEY } from "../helpers/common.js";
import { thresholds } from "../helpers/profiles.js";

const peakRate = Number(__ENV.STRESS_RATE || 40);
const stageDuration = __ENV.STAGE_DURATION || "30s";

export const options = {
  scenarios: {
    stress: {
      executor: "ramping-arrival-rate",
      startRate: 5,
      timeUnit: "1s",
      preAllocatedVUs: 20,
      maxVUs: Number(__ENV.MAX_VUS || 100),
      stages: [
        { target: 5, duration: stageDuration },
        { target: Math.min(20, peakRate), duration: stageDuration },
        { target: peakRate, duration: stageDuration },
        { target: 0, duration: stageDuration },
      ],
    },
  },
  thresholds: thresholds(1000),
};

export default function () {
  checked(prediction(BASE_URL, API_KEY), "prediction succeeded", (res) => res.status === 200);
}
