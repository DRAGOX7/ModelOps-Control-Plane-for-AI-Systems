export function arrivalProfile(defaultRate, defaultDuration, defaultVus) {
  const rate = Number(__ENV.RATE || defaultRate);
  const duration = __ENV.DURATION || defaultDuration;
  const maxVus = Number(__ENV.MAX_VUS || defaultVus);
  return {
    scenarios: {
      workload: {
        executor: "constant-arrival-rate",
        rate,
        timeUnit: "1s",
        duration,
        preAllocatedVUs: Math.min(maxVus, Math.max(1, Math.ceil(rate / 2))),
        maxVUs: maxVus,
      },
    },
  };
}

export function thresholds(p95 = 500) {
  return {
    http_req_failed: ["rate<0.01"],
    http_req_duration: [`p(95)<${p95}`],
  };
}
