import { describe, expect, it } from "vitest";
import { findSimilarActivities, pearsonCorrelation } from "./stats";
import type { GarminActivity } from "./api";

const activity = (id: string, distance_m: number | null, average_speed_mps: number | null): GarminActivity => ({
  id, name: "Course", sport_type: "running", sport_sub_type: null, started_at_utc: null,
  started_at_local: "2026-12-10T08:00:00", distance_m, duration_s: 1800,
  elapsed_duration_s: null, elevation_gain_m: null, average_speed_mps, calories_kcal: null,
  average_hr_bpm: null, max_hr_bpm: null, average_cadence: null, average_power_w: null,
  vo2_max: null, aerobic_training_effect: null, anaerobic_training_effect: null,
});

describe("pearsonCorrelation", () => {
  it("returns 1 for a perfect positive association", () => {
    expect(pearsonCorrelation([1, 2, 3], [2, 4, 6])).toBeCloseTo(1);
  });

  it("returns -1 for a perfect negative association", () => {
    expect(pearsonCorrelation([1, 2, 3], [6, 4, 2])).toBeCloseTo(-1);
  });

  it("returns null when the sample or variance is insufficient", () => {
    expect(pearsonCorrelation([1, 2], [2, 4])).toBeNull();
    expect(pearsonCorrelation([1, 1, 1], [2, 4, 6])).toBeNull();
  });

  it("rejects mismatched and non-finite observations", () => {
    expect(pearsonCorrelation([1, 2, 3], [1, 2])).toBeNull();
    expect(pearsonCorrelation([1, 2, Number.NaN], [1, 2, 3])).toBeNull();
  });
});

describe("findSimilarActivities", () => {
  it("returns other sessions with a similar measured distance, nearest first", () => {
    const selected = activity("selected", 10000, 3.2);
    const close = activity("close", 10400, 3.4);
    const farther = activity("farther", 10900, 3.6);
    const different = activity("different", 12000, 3.7);

    expect(findSimilarActivities([selected, different, farther, close], selected).map((item) => item.activity.id))
      .toEqual(["close", "farther"]);
  });

  it("does not infer comparables from missing distance or speed", () => {
    const selected = activity("selected", 5000, 3.2);
    expect(findSimilarActivities([activity("missing-speed", 5100, null)], selected)).toEqual([]);
    expect(findSimilarActivities([selected], activity("unknown-distance", null, 3.1))).toEqual([]);
  });
});
