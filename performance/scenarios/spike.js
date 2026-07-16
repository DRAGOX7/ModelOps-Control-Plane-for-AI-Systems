import { checked, prediction, readiness, BASE_URL, API_KEY } from "../helpers/common.js";
import { thresholds } from "../helpers/profiles.js";

const spikeRate = Number(__ENV.SPIKE_RATE || 75);
const stageDuration = __ENV.STAGE_DURATION || "30s";

export const options = {
  scenarios: {
    spike: {
      executor: "ramping-arrival-rate",
      startRate: 5,
      timeUnit: "1s",
      preAllocatedVUs: 20,
      maxVUs: Number(__ENV.MAX_VUS || 100),
      stages: [
        { target: 5, duration: stageDuration },
        { target: spikeRate, duration: stageDuration },
        { target: spikeRate, duration: stageDuration },
        { target: 5, duration: stageDuration },
        { target: 5, duration: stageDuration },
      ],
    },
  },
  thresholds: thresholds(1500),
};

export default function () {
  const response = __ITER % 10 === 0 ? readiness(BASE_URL) : prediction(BASE_URL, API_KEY);
  checked(response, "request recovered", (res) => res.status === 200);
}
